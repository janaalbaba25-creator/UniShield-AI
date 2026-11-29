import asyncio
import os
import socket
import ssl
from datetime import datetime, timezone
from urllib.parse import urlsplit
from uuid import uuid4
import httpx
import httpcore
import certifi
from httpcore._backends.anyio import AnyIOBackend
from httpcore._backends.base import AsyncNetworkBackend, AsyncNetworkStream, SOCKET_OPTION
from app.models.schemas import Finding, ScanResponse
from app.security.url_guard import UnsafeTarget, validate_target, validate_local_test_target, resolve_public_target

HEADERS = ['Strict-Transport-Security','Content-Security-Policy','X-Content-Type-Options','X-Frame-Options','Referrer-Policy','Permissions-Policy']
MAX_RESPONSE_BYTES = 1_000_000
SCAN_DEADLINE_SECONDS = 55
HTTP_CONNECT_TIMEOUT_SECONDS = 5
HTTP_READ_TIMEOUT_SECONDS = 20
HTTP_WRITE_TIMEOUT_SECONDS = 5
HTTP_POOL_TIMEOUT_SECONDS = 3

class ScanDeadlineExceeded(TimeoutError):
    """A complete assessment exceeded its wall-clock budget."""

class PinnedAsyncBackend(AsyncNetworkBackend):
    """Connect only to addresses captured by URL validation, never resolving at connect time."""
    def __init__(self, pinned: dict[tuple[str,int],tuple[str,...]]):
        self.pinned=pinned
        self.backend=AnyIOBackend()

    async def connect_tcp(self,host:str,port:int,timeout:float|None=None,local_address:str|None=None,socket_options:tuple[SOCKET_OPTION,...]|None=None)->AsyncNetworkStream:
        key=(host.rstrip('.').lower(),port)
        addresses=self.pinned.get(key)
        if not addresses: raise httpcore.ConnectError('No validated address is pinned for this target')
        last_error=None
        options=tuple(socket_options or ())
        for address in addresses:
            try:
                return await self.backend.connect_tcp(address,port,timeout,local_address,options)
            except (httpcore.ConnectError,httpcore.ConnectTimeout) as exc:
                last_error=exc
        if last_error: raise last_error
        raise httpcore.ConnectError('No validated address could be connected')

    async def connect_unix_socket(self,path:str,timeout:float|None=None,socket_options:tuple[SOCKET_OPTION,...]|None=None)->AsyncNetworkStream:
        return await self.backend.connect_unix_socket(path,timeout,tuple(socket_options or ()))

    async def sleep(self,seconds:float)->None:
        await self.backend.sleep(seconds)

class PinnedAsyncTransport(httpx.AsyncHTTPTransport):
    def __init__(self,verify:bool,pinned:dict[tuple[str,int],tuple[str,...]],cafile:str|None=None):
        super().__init__(verify=verify,trust_env=False)
        # Match HTTPX's normal verified CA source for public requests. Python's
        # platform OpenSSL paths can be empty or incomplete on developer hosts.
        # Local test targets may supply their dedicated CA explicitly.
        context=ssl.create_default_context(cafile=cafile or certifi.where()) if verify else ssl._create_unverified_context()
        self._pool=httpcore.AsyncConnectionPool(ssl_context=context,network_backend=PinnedAsyncBackend(pinned),max_connections=10,max_keepalive_connections=2,keepalive_expiry=2)

async def _read_bounded_response(client: httpx.AsyncClient, url: str) -> httpx.Response:
    """Read decoded response bytes incrementally and stop as soon as the cap is crossed."""
    async with client.stream('GET',url) as streamed:
        body=bytearray()
        async for chunk in streamed.aiter_bytes():
            if len(body)+len(chunk)>MAX_RESPONSE_BYTES:
                raise UnsafeTarget('Response exceeds the 1 MB assessment limit')
            body.extend(chunk)
        # aiter_bytes() returns decoded entity bytes. Do not carry the original
        # compression or wire-length metadata into the buffered response: HTTPX
        # would otherwise try to decode the already-decoded body a second time.
        headers=streamed.headers.copy()
        for name in ('content-encoding','content-length','transfer-encoding'):
            headers.pop(name,None)
        return httpx.Response(
            status_code=streamed.status_code,
            headers=headers,
            content=bytes(body),
            request=streamed.request,
            extensions=dict(streamed.extensions),
        )

def _finding(title, category, desc, evidence, severity, why, remediation, confidence='Observed directly in the HTTP response; behavior may differ by route or client.'):
    return Finding(id=title.lower().replace(' ','-'),title=title,category=category,description=desc,evidence=evidence,severity=severity,why=why,remediation=remediation,confidence=confidence)

def tls_evidence(url: str, addresses: tuple[str,...] | None = None, cafile: str | None = None) -> tuple[str, list[Finding]]:
    p=urlsplit(url)
    if p.scheme!='https': return 'Not assessed: target is HTTP only.', []
    host=p.hostname
    try:
        ctx=ssl.create_default_context(cafile=cafile or certifi.where())
        pinned_addresses=addresses or tuple(record[4][0] for record in socket.getaddrinfo(host,p.port or 443,type=socket.SOCK_STREAM))
        secured_connection=None
        last_error=None
        for address in pinned_addresses:
            try:
                raw=socket.create_connection((address,p.port or 443),timeout=4)
                secured_connection=ctx.wrap_socket(raw,server_hostname=host)
                break
            except (OSError,ssl.SSLError) as exc:
                last_error=exc
        if secured_connection is None:
            if last_error: raise last_error
            raise OSError('No validated TLS address available')
        with secured_connection as secured:
            cert=secured.getpeercert()
        expires=datetime.strptime(cert['notAfter'],'%b %d %H:%M:%S %Y %Z').replace(tzinfo=timezone.utc)
        days=(expires-datetime.now(timezone.utc)).days
        if days<0: return f'Certificate expired {abs(days)} day(s) ago.',[_finding('TLS certificate expired','TLS','The certificate is past its expiry date.',f'notAfter={cert["notAfter"]}','High','Browsers may reject the connection, and visitors cannot reliably verify the site identity.','Renew and deploy a certificate from a trusted certificate authority.')]
        if days<30: return f'Certificate valid; expires in {days} day(s).',[_finding('TLS certificate expires soon','TLS','The certificate is approaching its expiry date.',f'notAfter={cert["notAfter"]} ({days} days remaining)','Low','An expired certificate can interrupt secure access and trigger browser warnings.','Renew the certificate before its expiration; automate renewal where possible.')]
        return f'Certificate verified; expires {expires.date().isoformat()}.',[]
    except (OSError,ssl.SSLError,KeyError,ValueError) as exc:
        return f'TLS certificate could not be verified: {type(exc).__name__}.',[_finding('TLS certificate verification failed','TLS','The TLS connection could not be verified by the system trust store.',type(exc).__name__,'High','Visitors may see browser trust warnings or be unable to establish a secure connection.','Check the certificate chain, hostname, expiry, and TLS server configuration.','One connection attempt from this scanner; transient network and local trust-store conditions can affect the result.')]

def findings_from_response(headers: dict, cookies: list[str], is_https: bool) -> list[Finding]:
    h={k.lower():v for k,v in headers.items()}; out=[]
    if not is_https:
        out.append(_finding('HTTPS unavailable','Transport security','The final response was served over HTTP.',f'final_scheme=http','High','HTTP does not protect page contents from interception or modification in transit.','Enable HTTPS with a valid certificate and redirect HTTP traffic to HTTPS.'))
        hsts='strict-transport-security'
        evidence=f'Strict-Transport-Security: {h[hsts]}' if hsts in h else 'Strict-Transport-Security: not present; final_scheme=http'
        title='HSTS ignored on HTTP' if hsts in h else 'HSTS not assessed on HTTP'
        description='The response contains HSTS, but browsers ignore this header over HTTP.' if hsts in h else 'HSTS is effective only on HTTPS responses; this HTTP response cannot establish whether the HTTPS site sets it.'
        out.append(_finding(title,'HTTP headers',description,evidence,'Informational','Browsers honor HSTS only when received over a secure HTTPS connection.','Serve HSTS on the HTTPS response after confirming HTTPS is configured.','The observed response was HTTP; the HTTPS endpoint was not assessed by this scenario.'))
    elif 'strict-transport-security' not in h:
        out.append(_finding('HSTS header missing','Transport security','The HTTPS response does not include a Strict-Transport-Security header.','Strict-Transport-Security: not present','Medium','Without HSTS, browsers may first try an unencrypted connection on future visits.','After confirming HTTPS works across the site, add a suitable Strict-Transport-Security policy.'))
    for header,title,sev,why,fix in [
        ('content-security-policy','Content Security Policy missing','Medium','A CSP can limit which sources the browser loads and reduce the impact of some injection flaws.','Deploy a tested Content-Security-Policy that matches the site resources.'),
        ('x-content-type-options','X-Content-Type-Options missing','Low','Browsers may guess file types instead of respecting the declared content type.','Set X-Content-Type-Options: nosniff.'),
        ('x-frame-options','X-Frame-Options missing','Low','The response does not declare legacy framing restrictions.','Set an appropriate X-Frame-Options policy or use CSP frame-ancestors.'),
        ('referrer-policy','Referrer-Policy missing','Low','Referrer information may be shared more broadly than intended.','Set a suitable Referrer-Policy such as strict-origin-when-cross-origin.'),
        ('permissions-policy','Permissions-Policy missing','Informational','Browser features are not explicitly restricted by this response header.','Consider setting Permissions-Policy for features the site does not use.')]:
        if header not in h: out.append(_finding(title,'HTTP headers',f'The response does not include {header}.',f'{header}: not present',sev,why,fix))
    for value in cookies:
        lower=value.lower(); name=value.split('=',1)[0].strip() or '(unnamed cookie)'; missing=[]
        if is_https and 'secure' not in [x.strip().split('=',1)[0] for x in lower.split(';')[1:]]: missing.append('Secure')
        if 'httponly' not in [x.strip().split('=',1)[0] for x in lower.split(';')[1:]]: missing.append('HttpOnly')
        if not any(x.strip().startswith('samesite=') for x in lower.split(';')[1:]): missing.append('SameSite')
        if missing: out.append(_finding(f'Cookie {name} missing security attributes','Cookies',f'The Set-Cookie response for {name} omits one or more recommended security attributes.',f'Set-Cookie: {value[:240]} (missing: {", ".join(missing)})','Medium','Cookie attributes can reduce exposure to script access, accidental cross-site sending, and unencrypted transmission.','Review the cookie purpose and set Secure (HTTPS only), HttpOnly (server only where appropriate), and an appropriate SameSite value.','Applies to observed Set-Cookie headers on the final response only; other routes may set different cookies.'))
    return out

async def _request(url: str, *, local_test_ports: set[int] | None = None, fixture_token: str | None = None, fixture_header: str = 'x-unishield-test-fixture', ca_file: str | None = None) -> httpx.Response:
    if local_test_ports is None and (fixture_token is not None or ca_file is not None):
        raise UnsafeTarget('Local fixture credentials and CA trust are forbidden on public scans')
    pinned:dict[tuple[str,int],tuple[str,...]]={}
    if local_test_ports is None:
        def guard(value:str)->str:
            normalized,addresses=resolve_public_target(value)
            parsed=urlsplit(normalized)
            host=(parsed.hostname or '').encode('idna').decode('ascii').lower().rstrip('.')
            pinned[(host,parsed.port or (443 if parsed.scheme=='https' else 80))]=addresses
            return normalized
    else:
        def guard(value:str)->str:
            normalized=validate_local_test_target(value,local_test_ports)
            parsed=urlsplit(normalized)
            pinned[((parsed.hostname or '').lower(),parsed.port or (443 if parsed.scheme=='https' else 80))]=('127.0.0.1',)
            return normalized
    current=guard(url); seen=set()
    transport=PinnedAsyncTransport(local_test_ports is None,pinned,ca_file if local_test_ports is not None else None)
    redirect_chain=[]
    # Ask for an uncompressed response: this scanner needs headers and bounded
    # body bytes, not bandwidth optimization, and identity avoids CDN gzip
    # payloads that can fail HTTPX's streaming decoder before assessment.
    request_timeout=httpx.Timeout(
        connect=HTTP_CONNECT_TIMEOUT_SECONDS,
        read=HTTP_READ_TIMEOUT_SECONDS,
        write=HTTP_WRITE_TIMEOUT_SECONDS,
        pool=HTTP_POOL_TIMEOUT_SECONDS,
    )
    async with httpx.AsyncClient(timeout=request_timeout,follow_redirects=False,transport=transport,headers={'User-Agent':'UniShieldAI-PassiveAssessment/0.1','Accept-Encoding':'identity'}) as client:
        for _ in range(5):
            if current in seen: raise UnsafeTarget('Redirect loop detected')
            seen.add(current)
            response=await _read_bounded_response(client,current)
            if local_test_ports is not None:
                expected_token=fixture_token or os.getenv('UNISHIELD_TEST_FIXTURE_TOKEN')
                if not expected_token or response.headers.get(fixture_header)!=expected_token:
                    raise UnsafeTarget('Response did not match the dedicated local test fixture')
            if response.status_code not in {301,302,303,307,308}:
                final_url=urlsplit(str(response.url))
                final_host=(final_url.hostname or '').encode('idna').decode('ascii').lower().rstrip('.')
                final_port=final_url.port or (443 if final_url.scheme=='https' else 80)
                response.extensions['unishield_pinned_addresses']=pinned.get((final_host,final_port),())
                response.extensions['unishield_redirect_chain']=tuple(redirect_chain)
                return response
            location=response.headers.get('location')
            if not location:
                response.extensions['unishield_redirect_chain']=tuple(redirect_chain)
                return response
            destination=guard(str(httpx.URL(current).join(location)))
            redirect_chain.append((response.status_code,current,destination))
            current=destination
        raise UnsafeTarget('Too many redirects (maximum 4)')

async def _assess(url: str) -> ScanResponse:
    normalized=validate_target(url)
    http_redirect='Not assessed: input was HTTPS.'
    if urlsplit(normalized).scheme=='http':
        try:
            http_result=await _request(normalized)
            chain=http_result.extensions.get('unishield_redirect_chain',())
            initial_status=chain[0][0] if chain else http_result.status_code
            http_redirect=f'HTTP response: {initial_status}; final URL: {http_result.url}'
        except (httpx.HTTPError,UnsafeTarget) as exc: http_redirect=f'Could not establish HTTP redirect behavior: {type(exc).__name__}.'
    response=await _request(normalized)
    final_https=response.url.scheme=='https'
    tls_note,tls_findings=await asyncio.to_thread(tls_evidence,str(response.url),response.extensions.get('unishield_pinned_addresses')) if final_https else ('Not assessed: final response is HTTP.',[])
    findings=tls_findings+findings_from_response(dict(response.headers),response.headers.get_list('set-cookie'),final_https)
    if urlsplit(normalized).scheme=='http':
        findings.append(_finding('HTTP-to-HTTPS behavior','Transport security', 'Observed redirect behavior for the submitted HTTP URL.',http_redirect,'Informational' if 'https://' in http_redirect.lower() else 'Medium','Redirecting HTTP visits to HTTPS helps prevent visitors from staying on an unencrypted page.','Configure an HTTP 301 or 308 redirect to the HTTPS site after verifying all site routes support HTTPS.','One request path tested; behavior can vary by host, route, and client.'))
    deductions={'Critical':25,'High':15,'Medium':8,'Low':3,'Informational':0}
    score=max(0,100-sum(deductions[f.severity] for f in findings))
    status='Strong' if score>=85 else 'Needs attention' if score>=60 else 'At risk'
    return ScanResponse(id=str(uuid4()),target=str(response.url),score=score,status=status,createdAt=datetime.now(timezone.utc),findings=findings)

async def assess(url: str) -> ScanResponse:
    """Run the whole public assessment under one deadline, including probes and TLS."""
    try:
        async with asyncio.timeout(SCAN_DEADLINE_SECONDS):
            return await _assess(url)
    except TimeoutError as exc:
        raise ScanDeadlineExceeded('The assessment exceeded its time limit') from exc

async def assess_local_test(scenario: str, http_port: int, https_port: int) -> ScanResponse:
    """Exercise the same scanner against the explicitly configured local fixture only."""
    routes={
        'https_tls':f'https://127.0.0.1:{https_port}/scenario/headers',
        'headers':f'http://127.0.0.1:{http_port}/scenario/headers',
        'headers_missing':f'http://127.0.0.1:{http_port}/scenario/headers-missing',
        'cookies_missing':f'https://127.0.0.1:{https_port}/scenario/cookies-missing',
        'cookies_secure':f'https://127.0.0.1:{https_port}/scenario/cookies-secure',
        'redirect_to_https':f'http://127.0.0.1:{http_port}/scenario/redirect-to-https',
        'redirect_loop':f'http://127.0.0.1:{http_port}/scenario/redirect-loop',
    }
    target=routes[scenario]
    ports={http_port,https_port}
    redirect_evidence='Not applicable: this scenario does not test an HTTP redirect.'
    if scenario in {'redirect_to_https','redirect_loop'}:
        try:
            redirected=await _request(target,local_test_ports=ports)
            chain=redirected.extensions.get('unishield_redirect_chain',())
            initial_status=chain[0][0] if chain else redirected.status_code
            redirect_evidence=f'HTTP response: {initial_status}; final URL: {redirected.url}'
        except (httpx.HTTPError,UnsafeTarget) as exc:
            redirect_evidence=f'Redirect was safely rejected: {type(exc).__name__}: {exc}'
    response=await _request(target,local_test_ports=ports)
    is_https=response.url.scheme=='https'
    tls_note,tls_findings=await asyncio.to_thread(tls_evidence,str(response.url),response.extensions.get('unishield_pinned_addresses')) if is_https else ('Not assessed: fixture response is HTTP.',[])
    findings=tls_findings+findings_from_response(dict(response.headers),response.headers.get_list('set-cookie'),is_https)
    if scenario in {'redirect_to_https','redirect_loop'}:
        successful='final url: https://127.0.0.1:' in redirect_evidence.lower()
        findings.append(_finding('HTTP-to-HTTPS behavior','Transport security','Observed redirect behavior from the local fixture.',redirect_evidence,'Informational' if successful else 'Medium','Redirecting HTTP visits to HTTPS helps prevent visitors from staying on an unencrypted page.','Configure and verify an HTTP redirect to HTTPS.','Measured from the dedicated local test server; not a public site assessment.'))
    deductions={'Critical':25,'High':15,'Medium':8,'Low':3,'Informational':0}
    score=max(0,100-sum(deductions[f.severity] for f in findings))
    return ScanResponse(id=str(uuid4()),target=str(response.url),score=score,status='Strong' if score>=85 else 'Needs attention' if score>=60 else 'At risk',createdAt=datetime.now(timezone.utc),findings=findings,assessmentType='local-fixture')

async def assess_local_test_target(target: str, http_port: int, https_port: int, fixture_token: str, ca_file: str) -> ScanResponse:
    """Assess only the dedicated test-target host and its exact HTTP/HTTPS port pair."""
    ports={http_port,https_port}
    normalized=validate_local_test_target(target,ports)
    async def local_request(value: str) -> httpx.Response:
        return await _request(value,local_test_ports=ports,fixture_token=fixture_token,fixture_header='x-unishield-test-target',ca_file=ca_file)

    redirect_evidence='Not assessed: input was HTTPS.'
    if urlsplit(normalized).scheme=='http':
        try:
            observed=await local_request(normalized)
            chain=observed.extensions.get('unishield_redirect_chain',())
            initial_status=chain[0][0] if chain else observed.status_code
            redirect_evidence=f'HTTP response: {initial_status}; final URL: {observed.url}'
        except (httpx.HTTPError,UnsafeTarget) as exc:
            redirect_evidence=f'Could not establish local redirect behavior: {type(exc).__name__}.'

    response=await local_request(normalized)
    is_https=response.url.scheme=='https'
    tls_note,tls_findings=await asyncio.to_thread(tls_evidence,str(response.url),response.extensions.get('unishield_pinned_addresses'),ca_file) if is_https else ('Not assessed: final response is HTTP.',[])
    findings=tls_findings+findings_from_response(dict(response.headers),response.headers.get_list('set-cookie'),is_https)
    if urlsplit(normalized).scheme=='http':
        redirected_to_https='final url: https://127.0.0.1:' in redirect_evidence.lower()
        findings.append(_finding('HTTP-to-HTTPS behavior','Transport security','Observed redirect behavior for the dedicated local test website.',redirect_evidence,'Informational' if redirected_to_https else 'Medium','Redirecting HTTP visits to HTTPS helps prevent visitors from staying on an unencrypted page.','Enable and verify an HTTP-to-HTTPS redirect for every applicable route.','Measured from the dedicated local test website; this is not a public website assessment.'))
    deductions={'Critical':25,'High':15,'Medium':8,'Low':3,'Informational':0}
    score=max(0,100-sum(deductions[f.severity] for f in findings))
    return ScanResponse(id=str(uuid4()),target=str(response.url),score=score,status='Strong' if score>=85 else 'Needs attention' if score>=60 else 'At risk',createdAt=datetime.now(timezone.utc),findings=findings,assessmentType='local-test-target')
