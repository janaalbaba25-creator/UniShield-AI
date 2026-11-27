import asyncio

import httpx
import pytest
from fastapi import HTTPException
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request

from app import main
from app.models.schemas import LocalTestScanRequest, ScanRequest
from app.scanner import engine


def _request():
    return Request({
        'type': 'http', 'asgi': {'version': '3.0', 'spec_version': '2.3'},
        'http_version': '1.1', 'method': 'POST', 'scheme': 'http',
        'path': '/api/scan', 'raw_path': b'/api/scan', 'query_string': b'',
        'headers': [], 'client': ('127.0.0.1', 54325),
        'server': ('127.0.0.1', 8000),
    })


def test_hosted_scan_uses_process_local_guard_without_upstash_or_runtime_flags(monkeypatch):
    monkeypatch.setenv('VERCEL', '1')
    monkeypatch.delenv('UNISHIELD_PUBLIC_SCANNING_ENABLED', raising=False)
    monkeypatch.delenv('UNISHIELD_VERCEL_WAF_ACTIVE', raising=False)
    monkeypatch.delenv('UPSTASH_REDIS_REST_URL', raising=False)
    monkeypatch.delenv('UPSTASH_REDIS_REST_TOKEN', raising=False)
    monkeypatch.setattr(main.abuse, 'client_ip_for_request', lambda *_args, **_kwargs: '198.51.100.7')
    calls = []
    monkeypatch.setattr(main.abuse, 'reserve_rate_limit', lambda ip, **kw: calls.append(('rate', ip, kw)) or True)
    monkeypatch.setattr(main.abuse, 'acquire_concurrency', lambda **kw: calls.append(('acquire', kw)) or 'slot')
    monkeypatch.setattr(main.abuse, 'release_concurrency', lambda token: calls.append(('release', token)))
    expected = object()

    async def fake_assess(_target):
        return expected

    monkeypatch.setattr(main, 'assess', fake_assess)
    result = asyncio.run(main.scan(ScanRequest(target='https://example.test', authorization_confirmed=True), _request()))
    assert result is expected
    assert calls == [
        ('rate', '198.51.100.7', {'maximum': 3, 'window_seconds': 60}),
        ('acquire', {'maximum': 2, 'lease_seconds': 70}),
        ('release', 'slot'),
    ]


def test_hosted_scan_stops_when_process_local_rate_limit_is_exhausted(monkeypatch):
    monkeypatch.setenv('VERCEL', '1')
    monkeypatch.setenv('UNISHIELD_PUBLIC_SCANNING_ENABLED', '1')
    monkeypatch.setenv('UNISHIELD_VERCEL_WAF_ACTIVE', '1')
    monkeypatch.setattr(main.abuse, 'client_ip_for_request', lambda *_args, **_kwargs: '198.51.100.7')
    monkeypatch.setattr(main.abuse, 'reserve_rate_limit', lambda *_args, **_kwargs: False)
    assess_calls = []

    async def fake_assess(_target):
        assess_calls.append(True)

    monkeypatch.setattr(main, 'assess', fake_assess)
    with pytest.raises(HTTPException) as caught:
        asyncio.run(main.scan(ScanRequest(target='https://example.test', authorization_confirmed=True), _request()))
    assert caught.value.status_code == 429
    assert caught.value.headers == {'Retry-After': '60'}
    assert not assess_calls


def test_hosted_scan_rejects_when_process_local_concurrency_is_full(monkeypatch):
    monkeypatch.setenv('VERCEL', '1')
    monkeypatch.setenv('UNISHIELD_PUBLIC_SCANNING_ENABLED', '1')
    monkeypatch.setenv('UNISHIELD_VERCEL_WAF_ACTIVE', '1')
    monkeypatch.setattr(main.abuse, 'client_ip_for_request', lambda *_args, **_kwargs: '198.51.100.7')
    monkeypatch.setattr(main.abuse, 'acquire_concurrency', lambda **_kwargs: None)
    assess_calls = []

    async def fake_assess(_target):
        assess_calls.append(True)

    monkeypatch.setattr(main, 'assess', fake_assess)
    with pytest.raises(HTTPException) as caught:
        asyncio.run(main.scan(ScanRequest(target='https://example.test', authorization_confirmed=True), _request()))
    assert caught.value.status_code == 429
    assert not assess_calls


def test_scan_requires_permission_acknowledgement(monkeypatch):
    monkeypatch.delenv('VERCEL', raising=False)
    with pytest.raises(HTTPException) as caught:
        asyncio.run(main.scan(ScanRequest(target='https://example.test', authorization_confirmed=False), _request()))
    assert caught.value.status_code == 403


def test_local_test_endpoint_is_closed_on_vercel(monkeypatch):
    monkeypatch.setenv('VERCEL', '1')
    monkeypatch.setenv('UNISHIELD_ENABLE_LOCAL_TESTS', '1')
    with pytest.raises(HTTPException) as caught:
        asyncio.run(main.local_test_scan(LocalTestScanRequest(scenario='headers'), _request()))
    assert caught.value.status_code == 404


def test_cors_allows_configured_frontend_and_rejects_other_origins():
    cors = CORSMiddleware(main.app, allow_origins=[main.origin], allow_methods=['GET','POST'], allow_headers=['Content-Type'])
    assert cors.is_allowed_origin(main.origin)
    assert not cors.is_allowed_origin('https://unapproved.example')


def test_assessment_has_overall_deadline_for_a_slow_target(monkeypatch):
    monkeypatch.setattr(engine, 'SCAN_DEADLINE_SECONDS', 0.01)
    monkeypatch.setattr(engine, 'validate_target', lambda value: value)
    calls = []

    async def slow_request(url, **kwargs):
        calls.append(url)
        await asyncio.sleep(0.1)
        return httpx.Response(200, request=httpx.Request('GET', url))

    monkeypatch.setattr(engine, '_request', slow_request)
    with pytest.raises(engine.ScanDeadlineExceeded):
        asyncio.run(engine.assess('http://example.test/'))
    assert calls == ['http://example.test/']


def test_scanner_uses_bounded_read_timeout_with_overall_deadline(monkeypatch):
    captured = {}
    request = httpx.Request('GET', 'https://example.test/')

    class ResponseStream:
        def __init__(self):
            self.status_code = 200
            self.headers = httpx.Headers({'content-type': 'text/html'})
            self.request = request
            self.extensions = {}

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def aiter_bytes(self):
            yield b'<html>ok</html>'

    class FakeClient:
        def __init__(self, *, timeout, **_kwargs):
            captured['timeout'] = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        def stream(self, *_args, **_kwargs):
            return ResponseStream()

    monkeypatch.setattr(engine, 'resolve_public_target', lambda value: (value, ('93.184.216.34',)))
    monkeypatch.setattr(engine, 'PinnedAsyncTransport', lambda *_args, **_kwargs: object())
    monkeypatch.setattr(engine.httpx, 'AsyncClient', FakeClient)

    response = asyncio.run(engine._request('https://example.test/'))

    assert response.status_code == 200
    assert captured['timeout'].connect == 5
    assert captured['timeout'].read == 20
    assert captured['timeout'].write == 5
    assert captured['timeout'].pool == 3
    assert engine.SCAN_DEADLINE_SECONDS == 55
