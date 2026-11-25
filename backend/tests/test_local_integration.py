import asyncio
import os
import ssl
import socket
import tempfile
import threading
from http.server import ThreadingHTTPServer

import trustme
import httpx
from fastapi import HTTPException
from fastapi.testclient import TestClient
from starlette.requests import Request
import app.local_test_server as fixture_server
from app.main import app

def start_fixture():
    http=ThreadingHTTPServer(('127.0.0.1',0),fixture_server.FixtureHandler)
    try:
        https=ThreadingHTTPServer(('127.0.0.1',0),fixture_server.FixtureHandler)
    except Exception:
        http.server_close()
        raise
    selected=(http.server_port,https.server_port)
    if not all(49152<=port<=65535 for port in selected):
        http.server_close(); https.server_close()
        pytest.skip('OS did not assign loopback ports from the configured ephemeral range')
    fixture_server.HTTP_PORT=selected[0]
    fixture_server.HTTPS_PORT=selected[1]
    ca=trustme.CA(); certificate=ca.issue_cert('127.0.0.1')
    temp=tempfile.TemporaryDirectory(prefix='unishield-test-')
    cert_path=os.path.join(temp.name,'cert.pem'); key_path=os.path.join(temp.name,'key.pem')
    certificate.cert_chain_pems[0].write_to_path(cert_path); certificate.private_key_pem.write_to_path(key_path)
    context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); context.load_cert_chain(cert_path,key_path)
    https.socket=context.wrap_socket(https.socket,server_side=True)
    threads=[threading.Thread(target=server.serve_forever,daemon=True) for server in (http,https)]
    for thread in threads: thread.start()
    os.environ['UNISHIELD_ENABLE_LOCAL_TESTS']='1'
    os.environ['UNISHIELD_TEST_FIXTURE_TOKEN']='unit-test-fixture-token'
    fixture_server.FIXTURE_TOKEN='unit-test-fixture-token'
    os.environ['UNISHIELD_TEST_HTTP_PORT']=str(fixture_server.HTTP_PORT)
    os.environ['UNISHIELD_TEST_HTTPS_PORT']=str(fixture_server.HTTPS_PORT)
    return (http,https,threads,temp)

import pytest
@pytest.fixture(scope='module',autouse=True)
def local_fixture():
    servers=start_fixture()
    yield
    for server in servers[:2]: server.shutdown(); server.server_close()
    for thread in servers[2]: thread.join(timeout=2)
    servers[3].cleanup()
    for key in ('UNISHIELD_ENABLE_LOCAL_TESTS','UNISHIELD_TEST_HTTP_PORT','UNISHIELD_TEST_HTTPS_PORT','UNISHIELD_TEST_FIXTURE_TOKEN'): os.environ.pop(key,None)

def invoke(scenario):
    scope={'type':'http','asgi':{'version':'3.0','spec_version':'2.3'},'http_version':'1.1','method':'POST','scheme':'http','path':'/api/test-scan','raw_path':b'/api/test-scan','query_string':b'','headers':[],'client':('127.0.0.1',54321),'server':('127.0.0.1',8000)}
    request=Request(scope)
    from app.models.schemas import LocalTestScanRequest
    route=next(route for route in app.routes if getattr(route,'path',None)=='/api/test-scan')
    return asyncio.run(route.endpoint(LocalTestScanRequest(scenario=scenario),request))

def test_https_tls_inspects_live_self_signed_certificate():
    result=invoke('https_tls').model_dump(mode='json')
    assert result['target'].startswith('https://127.0.0.1:')
    finding=next(f for f in result['findings'] if f['category']=='TLS')
    assert finding['title']=='TLS certificate verification failed'
    assert 'SSLCertVerificationError' in finding['evidence']

def test_security_headers_are_read_from_live_fixture_response():
    response=httpx.get(f'http://127.0.0.1:{fixture_server.HTTP_PORT}/scenario/headers')
    observed={name.lower():response.headers.get(name) for name in ['Content-Security-Policy','Strict-Transport-Security','X-Content-Type-Options','X-Frame-Options','Referrer-Policy']}
    assert observed=={'content-security-policy':"default-src 'self'",'strict-transport-security':'max-age=31536000','x-content-type-options':'nosniff','x-frame-options':'DENY','referrer-policy':'strict-origin-when-cross-origin'}
    findings=invoke('headers').model_dump(mode='json')['findings']
    titles={f['title'] for f in findings}
    assert titles=={'HTTPS unavailable','HSTS ignored on HTTP'}
    assert 'Strict-Transport-Security: max-age=31536000' in next(f['evidence'] for f in findings if f['title']=='HSTS ignored on HTTP')

def test_missing_security_headers_are_reported_from_live_fixture_response():
    response=httpx.get(f'http://127.0.0.1:{fixture_server.HTTP_PORT}/scenario/headers-missing')
    assert not any(name in response.headers for name in ['content-security-policy','strict-transport-security','x-content-type-options','x-frame-options','referrer-policy'])
    result=invoke('headers_missing').model_dump(mode='json')
    by_title={f['title']:f for f in result['findings']}
    assert 'HTTPS unavailable' in by_title
    assert 'HSTS not assessed on HTTP' in by_title
    for title,header in [('Content Security Policy missing','content-security-policy'),('X-Content-Type-Options missing','x-content-type-options'),('X-Frame-Options missing','x-frame-options'),('Referrer-Policy missing','referrer-policy')]:
        assert title in by_title
        assert f'{header}: not present' in by_title[title]['evidence']

def test_hsts_is_checked_on_live_https_response_even_when_tls_certificate_is_untrusted():
    response=httpx.get(f'https://127.0.0.1:{fixture_server.HTTPS_PORT}/scenario/headers',verify=False)
    assert response.headers['strict-transport-security']=='max-age=31536000'
    findings=invoke('https_tls').model_dump(mode='json')['findings']
    assert any(f['title']=='TLS certificate verification failed' for f in findings)
    assert not any(f['title']=='HSTS header missing' for f in findings)

def test_cookie_flags_detect_missing_live_attributes():
    cookie=next(f for f in invoke('cookies_missing').model_dump(mode='json')['findings'] if f['category']=='Cookies')
    assert 'sid=test123; Path=/' in cookie['evidence']
    assert 'SameSite' in cookie['remediation']

def test_secure_cookie_attributes_are_not_reported_missing():
    assert not any(f['category']=='Cookies' for f in invoke('cookies_secure').model_dump(mode='json')['findings'])

def test_redirect_to_https_is_followed_and_reported_from_live_fixture():
    result=invoke('redirect_to_https').model_dump(mode='json')
    assert result['target'].startswith('https://127.0.0.1:')
    finding=next(f for f in result['findings'] if f['title']=='HTTP-to-HTTPS behavior')
    assert finding['severity']=='Informational'
    assert 'final URL: https://127.0.0.1:' in finding['evidence']

def test_redirect_loop_is_blocked_by_redirect_guard():
    with pytest.raises(HTTPException) as caught: invoke('redirect_loop')
    assert caught.value.status_code==400
    assert 'Redirect loop detected' in caught.value.detail

def test_test_mode_can_be_disabled(monkeypatch):
    monkeypatch.setenv('UNISHIELD_ENABLE_LOCAL_TESTS','0')
    with pytest.raises(HTTPException) as caught: invoke('headers')
    assert caught.value.status_code==404

def test_local_endpoint_rejects_unapproved_fixture_ports(monkeypatch):
    monkeypatch.setenv('UNISHIELD_TEST_HTTP_PORT','18000')
    monkeypatch.setenv('UNISHIELD_TEST_HTTPS_PORT','18001')
    with pytest.raises(HTTPException) as caught: invoke('headers')
    assert caught.value.status_code==503

def test_local_test_mode_is_disabled_in_production(monkeypatch):
    monkeypatch.setenv('UNISHIELD_ENABLE_LOCAL_TESTS','1')
    monkeypatch.setenv('ENVIRONMENT','production')
    with pytest.raises(HTTPException) as caught: invoke('headers')
    assert caught.value.status_code==404

def test_local_endpoint_rejects_non_fixture_server_response(monkeypatch):
    monkeypatch.setenv('UNISHIELD_TEST_FIXTURE_TOKEN','not-the-fixture-token')
    with pytest.raises(HTTPException) as caught: invoke('headers')
    assert caught.value.status_code==400
    assert 'did not match the dedicated local test fixture' in caught.value.detail

def test_real_http_api_route_scans_fixture(monkeypatch):
    monkeypatch.setenv('UNISHIELD_ENABLE_LOCAL_TESTS','1')
    with TestClient(app,client=('127.0.0.1',54322)) as client:
        response=client.post('/api/test-scan',json={'scenario':'headers'})
    assert response.status_code==200,response.text
    assert response.json()['target'].startswith('http://127.0.0.1:')

def test_streaming_size_limit_against_live_fixture():
    from app.scanner.engine import _request
    from app.security.url_guard import UnsafeTarget
    with pytest.raises(UnsafeTarget,match='1 MB assessment limit'):
        asyncio.run(_request(f'http://127.0.0.1:{fixture_server.HTTP_PORT}/scenario/oversized',local_test_ports={fixture_server.HTTP_PORT,fixture_server.HTTPS_PORT}))

def test_public_scan_endpoint_keeps_blocking_loopback():
    with TestClient(app,client=('127.0.0.1',54323)) as client:
        response=client.post('/api/scan',json={'target':'http://127.0.0.1/','authorization_confirmed':True})
    assert response.status_code==400
    assert 'not allowed' in response.json()['detail'].lower()

def test_public_scan_endpoint_requires_explicit_authorization():
    with TestClient(app,client=('127.0.0.1',54324)) as client:
        response=client.post('/api/scan',json={'target':'https://example.com'})
    assert response.status_code==403
    assert 'explicit permission' in response.json()['detail']
