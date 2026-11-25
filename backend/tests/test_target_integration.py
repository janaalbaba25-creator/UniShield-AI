import os
from pathlib import Path
import socket
import ssl
import sys
import tempfile
import threading

import httpx
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'test-target'))
import server as test_target
from app.main import app


def ephemeral_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


@pytest.fixture(scope='module')
def lab():
    ports = set()
    while len(ports) < 3:
        ports.add(ephemeral_port())
    http_port, https_port, control_port = ports
    cert_dir = tempfile.TemporaryDirectory(prefix='unishield-test-target-')
    token = 'test-target-identity-token'
    state = test_target.ProfileState()
    servers, ca_file = test_target.create_servers(http_port, https_port, control_port, token, cert_dir.name, state)
    threads = [threading.Thread(target=server.serve_forever, daemon=True) for server in servers]
    for thread in threads:
        thread.start()
    env = {
        'UNISHIELD_ENABLE_TEST_TARGET': '1',
        'UNISHIELD_TARGET_HTTP_PORT': str(http_port),
        'UNISHIELD_TARGET_HTTPS_PORT': str(https_port),
        'UNISHIELD_TARGET_CONTROL_PORT': str(control_port),
        'UNISHIELD_TARGET_FIXTURE_TOKEN': token,
        'UNISHIELD_TARGET_CA_FILE': ca_file,
    }
    old = {key: os.environ.get(key) for key in env}
    os.environ.update(env)
    try:
        yield {
            'http': f'http://127.0.0.1:{http_port}',
            'https': f'https://127.0.0.1:{https_port}',
            'control': f'http://127.0.0.1:{control_port}',
            'http_port': http_port,
            'https_port': https_port,
            'token': token,
            'ca_file': ca_file,
            'state': state,
        }
    finally:
        for key, value in old.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        for server in servers:
            server.shutdown()
            server.server_close()
        for thread in threads:
            thread.join(timeout=2)
        cert_dir.cleanup()


def reset_profile(lab, profile='secure'):
    return lab['state'].update({'profile': profile})


def test_secure_profile_returns_real_headers_trusted_tls_and_cookie_attributes(lab):
    reset_profile(lab)
    context = ssl.create_default_context(cafile=lab['ca_file'])
    with httpx.Client(verify=context, follow_redirects=False) as client:
        response = client.get(lab['https'] + '/scenario/headers')
        cookie = client.get(lab['https'] + '/scenario/cookie')
        redirect = client.get(lab['http'] + '/')
    assert response.status_code == 200
    assert response.headers['strict-transport-security'] == 'max-age=31536000; includeSubDomains'
    assert response.headers['content-security-policy'].startswith("default-src 'self'")
    assert response.headers['x-content-type-options'] == 'nosniff'
    assert response.headers['x-frame-options'] == 'DENY'
    assert response.headers['referrer-policy'] == 'strict-origin-when-cross-origin'
    assert response.headers['permissions-policy'] == 'camera=(), microphone=(), geolocation=()'
    assert 'Secure' in cookie.headers['set-cookie']
    assert 'HttpOnly' in cookie.headers['set-cookie']
    assert 'SameSite=Lax' in cookie.headers['set-cookie']
    assert redirect.status_code == 308
    assert redirect.headers['location'].startswith(lab['https'])


def test_misconfigured_profile_omits_headers_and_cookie_flags(lab):
    reset_profile(lab, 'misconfigured')
    context = ssl.create_default_context(cafile=lab['ca_file'])
    response = httpx.get(lab['https'] + '/scenario/headers', verify=context)
    cookie = httpx.get(lab['https'] + '/scenario/cookie', verify=context)
    plain = httpx.get(lab['http'] + '/', follow_redirects=False)
    for header in ('strict-transport-security', 'content-security-policy', 'x-content-type-options', 'x-frame-options', 'referrer-policy', 'permissions-policy'):
        assert header not in response.headers
    assert 'Secure' not in cookie.headers['set-cookie']
    assert 'HttpOnly' not in cookie.headers['set-cookie']
    assert 'SameSite=' not in cookie.headers['set-cookie']
    assert plain.status_code == 200
    assert 'location' not in plain.headers


def test_custom_profile_updates_actual_response_and_dashboard_origin_is_checked(lab):
    reset_profile(lab)
    response = httpx.post(
        lab['control'] + '/api/profile',
        headers={'Origin': lab['control']},
        json={'profile': 'custom', 'headers': {'csp': False, 'xContentTypeOptions': False}, 'cookie': {'httpOnly': False, 'sameSite': ''}, 'redirectHttp': False, 'redirectStatus': 307},
    )
    assert response.status_code == 200
    assert response.json()['profile'] == 'custom'
    context = ssl.create_default_context(cafile=lab['ca_file'])
    target_response = httpx.get(lab['https'] + '/scenario/headers', verify=context)
    cookie_response = httpx.get(lab['https'] + '/scenario/cookie', verify=context)
    redirect_response = httpx.get(lab['http'] + '/', follow_redirects=False)
    assert 'content-security-policy' not in target_response.headers
    assert 'x-content-type-options' not in target_response.headers
    assert 'x-frame-options' in target_response.headers
    assert 'HttpOnly' not in cookie_response.headers['set-cookie']
    assert 'SameSite=' not in cookie_response.headers['set-cookie']
    assert redirect_response.status_code == 200
    forged = httpx.post(lab['control'] + '/api/profile', headers={'Origin': 'http://attacker.invalid'}, json={'profile': 'secure'})
    assert forged.status_code == 403


@pytest.mark.parametrize('status', [301, 302, 303, 307, 308])
def test_redirect_status_scenarios_return_selected_real_status(lab, status):
    reset_profile(lab)
    response = httpx.get(f"{lab['http']}/scenario/redirect-status/{status}", follow_redirects=False)
    assert response.status_code == status
    assert response.headers['location'].endswith('/security-info')


def test_required_local_pages_are_real_html_responses(lab):
    reset_profile(lab, 'misconfigured')
    for path, marker in [('/', 'Welcome to the test lab'), ('/about', 'About this lab'), ('/contact', 'Contact'), ('/login-demo', 'Login demo'), ('/security-info', 'Security test information')]:
        response = httpx.get(lab['http'] + path)
        assert response.status_code == 200
        assert response.headers['content-type'].startswith('text/html')
        assert marker in response.text
        assert 'UniShield Security Test Lab' in response.text


def test_scanner_uses_real_secure_profile_and_reports_local_source(lab):
    reset_profile(lab)
    with TestClient(app, client=('127.0.0.1', 53001)) as client:
        response = client.post('/api/test-target-scan', json={'target': lab['https'] + '/scenario/cookie'})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result['assessmentType'] == 'local-test-target'
    assert result['score'] == 100
    assert not result['findings']
    assert result['target'].startswith(lab['https'])


def test_scanner_finds_misconfigured_profile_from_live_responses(lab):
    reset_profile(lab, 'misconfigured')
    with TestClient(app, client=('127.0.0.1', 53002)) as client:
        https_result = client.post('/api/test-target-scan', json={'target': lab['https'] + '/scenario/cookie'})
        http_result = client.post('/api/test-target-scan', json={'target': lab['http'] + '/scenario/headers'})
    assert https_result.status_code == 200, https_result.text
    titles = {finding['title'] for finding in https_result.json()['findings']}
    assert 'TLS certificate verification failed' not in titles
    assert 'HSTS header missing' in titles
    assert 'Content Security Policy missing' in titles
    assert 'X-Content-Type-Options missing' in titles
    assert 'X-Frame-Options missing' in titles
    assert 'Referrer-Policy missing' in titles
    assert 'Permissions-Policy missing' in titles
    assert any(title.startswith('Cookie ') for title in titles)
    assert http_result.status_code == 200, http_result.text
    http_titles = {finding['title'] for finding in http_result.json()['findings']}
    assert 'HTTPS unavailable' in http_titles
    assert 'HTTP-to-HTTPS behavior' in http_titles
    assert 'HTTP response: 200' in next(item['evidence'] for item in http_result.json()['findings'] if item['title'] == 'HTTP-to-HTTPS behavior')
    assert https_result.json()['score'] < 100


def test_scanner_follows_http_to_https_and_reports_actual_redirect_code(lab):
    reset_profile(lab, 'secure')
    response = httpx.post(lab['control'] + '/api/profile', headers={'Origin': lab['control']}, json={'redirectStatus': 307})
    assert response.status_code == 200
    with TestClient(app, client=('127.0.0.1', 53003)) as client:
        result = client.post('/api/test-target-scan', json={'target': lab['http'] + '/scenario/headers'})
    assert result.status_code == 200, result.text
    redirect = next(item for item in result.json()['findings'] if item['title'] == 'HTTP-to-HTTPS behavior')
    assert redirect['severity'] == 'Informational'
    assert 'HTTP response: 307' in redirect['evidence']
    assert 'final URL: https://127.0.0.1:' in redirect['evidence']


def test_redirect_loop_is_safely_blocked_by_local_scanner(lab):
    with TestClient(app, client=('127.0.0.1', 53004)) as client:
        result = client.post('/api/test-target-scan', json={'target': lab['http'] + '/scenario/redirect-loop'})
    assert result.status_code == 400
    assert 'Redirect loop detected' in result.json()['detail']


@pytest.mark.parametrize('target', [
    'http://localhost:49152/',
    'http://127.0.0.2:49152/',
    'http://10.0.0.2:49152/',
    'http://127.0.0.1:18000/',
    'http://127.0.0.1:8080/',
    'file:///etc/passwd',
])
def test_local_target_scanner_rejects_non_target_destinations(lab, target):
    with TestClient(app, client=('127.0.0.1', 53005)) as client:
        response = client.post('/api/test-target-scan', json={'target': target})
    assert response.status_code == 400


def test_local_target_scanner_checks_runtime_target_identity(lab, monkeypatch):
    monkeypatch.setenv('UNISHIELD_TARGET_FIXTURE_TOKEN', 'incorrect-target-token')
    with TestClient(app, client=('127.0.0.1', 53006)) as client:
        response = client.post('/api/test-target-scan', json={'target': lab['https'] + '/scenario/headers'})
    assert response.status_code == 400
    assert 'did not match the dedicated local test fixture' in response.json()['detail']


def test_local_target_scanner_is_unavailable_in_production(lab, monkeypatch):
    monkeypatch.setenv('ENVIRONMENT', 'production')
    with TestClient(app, client=('127.0.0.1', 53007)) as client:
        response = client.post('/api/test-target-scan', json={'target': lab['https'] + '/'})
    assert response.status_code == 404
