import socket
import gzip
import httpx
import pytest
from app.scanner import engine
from app.security.url_guard import UnsafeTarget, validate_target, validate_local_test_target
from app.scanner.engine import findings_from_response, PinnedAsyncBackend
from app.security.url_guard import resolve_public_target
import asyncio

def test_pinned_public_transport_uses_certifi_for_verified_tls(monkeypatch):
    calls=[]
    original=engine.ssl.create_default_context
    def capture_context(*args,**kwargs):
        calls.append(kwargs.get('cafile'))
        return original(*args,**kwargs)
    monkeypatch.setattr(engine.ssl,'create_default_context',capture_context)
    transport=engine.PinnedAsyncTransport(True,{('example.test',443):('8.8.8.8',)})
    try:
        assert calls
        assert all(path==engine.certifi.where() for path in calls)
    finally:
        asyncio.run(transport.aclose())

def test_tls_evidence_uses_certifi_bundle_by_default(monkeypatch):
    calls=[]
    def fail_context(*,cafile=None):
        calls.append(cafile)
        raise engine.ssl.SSLError('test only')
    monkeypatch.setattr(engine.ssl,'create_default_context',fail_context)
    engine.tls_evidence('https://example.test/',('8.8.8.8',))
    assert calls==[engine.certifi.where()]

def resolver_for(address):
    return lambda host,port,type: [(socket.AF_INET,socket.SOCK_STREAM,6,'',(address,port))]

@pytest.mark.parametrize('address',['127.0.0.1','10.0.0.2','169.254.169.254','192.168.1.2','::1'])
def test_blocks_non_public_ip(address):
    with pytest.raises(UnsafeTarget): validate_target('https://example.test',resolver_for(address))

def test_accepts_public_address():
    assert validate_target('https://example.test/path',resolver_for('8.8.8.8'))=='https://example.test/path'

def test_rejects_unsafe_scheme_and_port():
    with pytest.raises(UnsafeTarget): validate_target('file:///etc/passwd',resolver_for('8.8.8.8'))
    with pytest.raises(UnsafeTarget): validate_target('https://example.test:8443',resolver_for('8.8.8.8'))

def test_rejects_userinfo():
    with pytest.raises(UnsafeTarget): validate_target('https://user:pass@example.test',resolver_for('8.8.8.8'))

def test_missing_headers_are_reported_with_evidence():
    fs=findings_from_response({},[],True)
    assert 'Strict-Transport-Security: not present' in [f.evidence for f in fs]
    assert any(f.title=='Content Security Policy missing' for f in fs)

def test_missing_security_headers_are_still_checked_on_http():
    findings=findings_from_response({},[],False)
    by_title={f.title:f for f in findings}
    assert 'HTTPS unavailable' in by_title
    assert 'HSTS not assessed on HTTP' in by_title
    for title,header in [('Content Security Policy missing','content-security-policy'),('X-Content-Type-Options missing','x-content-type-options'),('X-Frame-Options missing','x-frame-options'),('Referrer-Policy missing','referrer-policy'),('Permissions-Policy missing','permissions-policy')]:
        assert title in by_title
        assert f'{header}: not present' in by_title[title].evidence

def test_present_security_headers_are_recognized_independently_of_https():
    headers={'Strict-Transport-Security':'max-age=31536000','Content-Security-Policy':"default-src 'self'",'X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'strict-origin-when-cross-origin','Permissions-Policy':'camera=(), microphone=()'}
    findings=findings_from_response(headers,[],False)
    titles={f.title for f in findings}
    assert titles=={'HTTPS unavailable','HSTS ignored on HTTP'}
    assert 'Strict-Transport-Security: max-age=31536000' in next(f.evidence for f in findings if f.title=='HSTS ignored on HTTP')
    assert not any('header missing' in title.lower() for title in titles)

def test_all_present_security_headers_are_accepted_over_https():
    headers={'Strict-Transport-Security':'max-age=31536000','Content-Security-Policy':"default-src 'self'",'X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'strict-origin-when-cross-origin','Permissions-Policy':'camera=(), microphone=()'}
    assert findings_from_response(headers,[],True)==[]

def test_cookie_attribute_parsing():
    fs=findings_from_response({'Strict-Transport-Security':'max-age=123'},['sid=abc; Path=/; HttpOnly'],True)
    cookie=next(f for f in fs if f.category=='Cookies')
    assert 'sid=abc; Path=/; HttpOnly' in cookie.evidence
    assert 'missing: Secure, SameSite' in cookie.evidence
    assert 'HttpOnly' in cookie.evidence

def test_secure_cookie_is_not_flagged_for_secure_or_samesite():
    fs=findings_from_response({'Strict-Transport-Security':'x','Content-Security-Policy':'x','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer','Permissions-Policy':'camera=()'},['sid=abc; Secure; HttpOnly; SameSite=Lax'],True)
    assert not [f for f in fs if f.category=='Cookies']

def test_local_test_guard_is_exact_loopback_and_port_only():
    assert validate_local_test_target('http://127.0.0.1:18765/path',{18765,18766})=='http://127.0.0.1:18765/path'
    for url in ('http://localhost:18765/','http://127.0.0.2:18765/','http://10.0.0.2:18765/','http://127.0.0.1:8080/'):
        with pytest.raises(UnsafeTarget): validate_local_test_target(url,{18765,18766})
    with pytest.raises(UnsafeTarget): validate_target('http://127.0.0.1:18765/',lambda *args,**kwargs: [(socket.AF_INET,socket.SOCK_STREAM,6,'',('127.0.0.1',18765))])

def test_http_transport_uses_the_validated_dns_address_without_re_resolving():
    calls=[]
    answers=[
        [(socket.AF_INET,socket.SOCK_STREAM,6,'',('8.8.8.8',443))],
        [(socket.AF_INET,socket.SOCK_STREAM,6,'',('127.0.0.1',443))],
    ]
    def resolver(*args,**kwargs):
        calls.append(args[0]); return answers[len(calls)-1]
    url,addresses=resolve_public_target('https://example.test',resolver)
    assert url=='https://example.test'
    assert addresses==('8.8.8.8',)
    class CaptureBackend:
        host=None
        async def connect_tcp(self,host,port,timeout=None,local_address=None,socket_options=None):
            self.host=host
            return 'connected'
    pinned=PinnedAsyncBackend({('example.test',443):addresses})
    capture=CaptureBackend(); pinned.backend=capture
    assert asyncio.run(pinned.connect_tcp('example.test',443))=='connected'
    assert capture.host=='8.8.8.8'
    assert calls==['example.test']

def test_response_size_limit_stops_streaming_on_first_over_limit_chunk(monkeypatch):
    monkeypatch.setattr(engine,'MAX_RESPONSE_BYTES',10)
    chunks=[b'12345',b'67890',b'x',b'unread']
    consumed=[]
    class ChunkStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            for chunk in chunks:
                consumed.append(chunk)
                yield chunk
        async def aclose(self):
            pass
    def handler(request):
        return httpx.Response(200,stream=ChunkStream(),request=request)

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with pytest.raises(UnsafeTarget,match='1 MB assessment limit'):
                await engine._read_bounded_response(client,'https://example.test/')

    asyncio.run(run())
    assert consumed==chunks[:3]

def test_scanner_requests_identity_encoding_for_cdn_response_safety(monkeypatch):
    observed={}
    body=b'<!doctype html><title>public page</title>'
    def handler(request):
        observed['accept_encoding']=request.headers.get('accept-encoding')
        return httpx.Response(200,headers={'Content-Type':'text/html'},content=body,request=request)
    monkeypatch.setattr(engine,'resolve_public_target',lambda value:(value,('93.184.216.34',)))
    monkeypatch.setattr(engine,'PinnedAsyncTransport',lambda verify,pinned,cafile=None:httpx.MockTransport(handler))

    response=asyncio.run(engine._request('https://example.test/'))

    assert observed['accept_encoding']=='identity'
    assert response.status_code==200
    assert response.content==body

@pytest.mark.parametrize(('target','body'),[
    pytest.param('https://mango-player-03670742.figma.site/',b'<!doctype html><title>Figma Make App</title>',id='figma-gzip-html'),
    pytest.param('https://quantum-web-lab.onrender.com/',b'<!doctype html><title>Quantum Security Lab</title>',id='render-gzip-html'),
])
def test_bounded_response_does_not_decode_gzip_body_twice(target,body):
    compressed=gzip.compress(body)
    def handler(request):
        return httpx.Response(200,headers={'Content-Type':'text/html','Content-Encoding':'gzip','Content-Length':str(len(compressed))},content=compressed,request=request)

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await engine._read_bounded_response(client,target)

    response=asyncio.run(run())

    assert response.status_code==200
    assert response.content==body
    assert response.headers.get('content-encoding') is None
    assert response.headers.get('transfer-encoding') is None
    assert int(response.headers['content-length'])==len(body)

def test_https_assessment_does_not_claim_http_to_https_redirect_was_checked(monkeypatch):
    headers={'Strict-Transport-Security':'max-age=31536000','Content-Security-Policy':"default-src 'self'",'X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'strict-origin-when-cross-origin','Permissions-Policy':'camera=()'}
    async def fake_request(url, **kwargs):
        request=httpx.Request('GET',url)
        return httpx.Response(200,headers=headers,request=request,extensions={'unishield_pinned_addresses':('203.0.113.5',)})
    monkeypatch.setattr(engine,'validate_target',lambda url:url)
    monkeypatch.setattr(engine,'_request',fake_request)
    monkeypatch.setattr(engine,'tls_evidence',lambda *args:('Certificate verified; test stub.',[]))

    result=asyncio.run(engine.assess('https://example.test'))

    assert not any(f.title=='HTTP-to-HTTPS behavior' for f in result.findings)

def test_http_assessment_reports_observed_http_to_https_redirect(monkeypatch):
    headers={'Strict-Transport-Security':'max-age=31536000','Content-Security-Policy':"default-src 'self'",'X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'strict-origin-when-cross-origin','Permissions-Policy':'camera=()'}
    async def fake_request(url, **kwargs):
        final_url='https://example.test/' if url.startswith('http://') else url
        request=httpx.Request('GET',final_url)
        return httpx.Response(200,headers=headers,request=request,extensions={'unishield_pinned_addresses':('203.0.113.5',)})
    monkeypatch.setattr(engine,'validate_target',lambda url:url)
    monkeypatch.setattr(engine,'_request',fake_request)
    monkeypatch.setattr(engine,'tls_evidence',lambda *args:('Certificate verified; test stub.',[]))

    result=asyncio.run(engine.assess('http://example.test'))
    finding=next(f for f in result.findings if f.title=='HTTP-to-HTTPS behavior')

    assert finding.severity=='Informational'
    assert 'final URL: https://example.test/' in finding.evidence
