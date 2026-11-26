import asyncio

import httpx
import pytest
from fastapi import HTTPException
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request

from app import main
from app.scanner import engine
from app.models.schemas import LocalTestScanRequest, ScanRequest


def _request():
    return Request({
        'type': 'http', 'asgi': {'version': '3.0', 'spec_version': '2.3'},
        'http_version': '1.1', 'method': 'POST', 'scheme': 'http',
        'path': '/api/scan', 'raw_path': b'/api/scan', 'query_string': b'',
        'headers': [], 'client': ('127.0.0.1', 54325),
        'server': ('127.0.0.1', 8000),
    })


def test_public_scan_is_closed_in_vercel_preview(monkeypatch):
    monkeypatch.setenv('VERCEL', '1')
    monkeypatch.setenv('VERCEL_ENV', 'preview')
    with pytest.raises(HTTPException) as caught:
        asyncio.run(main.scan(ScanRequest(target='https://example.test', authorization_confirmed=True), _request()))
    assert caught.value.status_code == 503
    assert 'abuse protection' in caught.value.detail


@pytest.mark.parametrize('environment', ['production', 'preview'])
def test_public_scan_is_closed_in_hosted_environments(monkeypatch, environment):
    monkeypatch.delenv('VERCEL', raising=False)
    monkeypatch.setenv('VERCEL_ENV', environment)
    with pytest.raises(HTTPException) as caught:
        asyncio.run(main.scan(ScanRequest(target='https://example.test', authorization_confirmed=True), _request()))
    assert caught.value.status_code == 503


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


def test_hosted_scanning_requires_enabled_flag_and_shared_store(monkeypatch):
    monkeypatch.setenv('VERCEL', '1')
    monkeypatch.setenv('UNISHIELD_PUBLIC_SCANNING_ENABLED', '1')
    monkeypatch.delenv('UPSTASH_REDIS_REST_URL', raising=False)
    monkeypatch.delenv('UPSTASH_REDIS_REST_TOKEN', raising=False)
    with pytest.raises(HTTPException) as caught:
        asyncio.run(main.scan(ScanRequest(target='https://example.test', authorization_confirmed=True), _request()))
    assert caught.value.status_code == 503
    assert 'abuse protection' in caught.value.detail


def test_hosted_scan_runs_only_after_shared_controls_reserve_capacity(monkeypatch):
    from unittest.mock import AsyncMock

    monkeypatch.setenv('VERCEL', '1')
    monkeypatch.setenv('UNISHIELD_PUBLIC_SCANNING_ENABLED', '1')
    monkeypatch.setenv('UPSTASH_REDIS_REST_URL', 'https://demo.upstash.io')
    monkeypatch.setenv('UPSTASH_REDIS_REST_TOKEN', 'not-a-real-test-token')
    monkeypatch.setattr(main.abuse, 'client_ip_for_request', lambda _request, **_kwargs: '203.0.113.10')
    rate_limit = AsyncMock(return_value=True)
    acquire = AsyncMock(return_value='lease-1')
    release = AsyncMock()
    monkeypatch.setattr(main.abuse, 'reserve_rate_limit', rate_limit)
    monkeypatch.setattr(main.abuse, 'acquire_concurrency', acquire)
    monkeypatch.setattr(main.abuse, 'release_concurrency', release)
    expected = object()
    assess = AsyncMock(return_value=expected)
    monkeypatch.setattr(main, 'assess', assess)

    result = asyncio.run(main.scan(ScanRequest(target='https://example.test', authorization_confirmed=True), _request()))
    assert result is expected
    rate_limit.assert_awaited_once_with('203.0.113.10', maximum=3, window_seconds=600)
    acquire.assert_awaited_once_with(maximum=3, lease_seconds=75)
    assess.assert_awaited_once()
    release.assert_awaited_once_with('lease-1')


def test_hosted_scan_fails_closed_if_rate_limit_is_exhausted(monkeypatch):
    from unittest.mock import AsyncMock

    monkeypatch.setenv('VERCEL', '1')
    monkeypatch.setenv('UNISHIELD_PUBLIC_SCANNING_ENABLED', '1')
    monkeypatch.setenv('UPSTASH_REDIS_REST_URL', 'https://demo.upstash.io')
    monkeypatch.setenv('UPSTASH_REDIS_REST_TOKEN', 'not-a-real-test-token')
    monkeypatch.setattr(main.abuse, 'client_ip_for_request', lambda _request, **_kwargs: '203.0.113.10')
    monkeypatch.setattr(main.abuse, 'reserve_rate_limit', AsyncMock(return_value=False))
    acquire = AsyncMock()
    assess = AsyncMock()
    monkeypatch.setattr(main.abuse, 'acquire_concurrency', acquire)
    monkeypatch.setattr(main, 'assess', assess)

    with pytest.raises(HTTPException) as caught:
        asyncio.run(main.scan(ScanRequest(target='https://example.test', authorization_confirmed=True), _request()))
    assert caught.value.status_code == 429
    acquire.assert_not_awaited()
    assess.assert_not_awaited()


def test_hosted_scan_fails_closed_when_shared_store_is_unavailable(monkeypatch):
    from unittest.mock import AsyncMock

    monkeypatch.setenv('VERCEL', '1')
    monkeypatch.setenv('UNISHIELD_PUBLIC_SCANNING_ENABLED', '1')
    monkeypatch.setenv('UPSTASH_REDIS_REST_URL', 'https://demo.upstash.io')
    monkeypatch.setenv('UPSTASH_REDIS_REST_TOKEN', 'not-a-real-test-token')
    monkeypatch.setattr(main.abuse, 'client_ip_for_request', lambda _request, **_kwargs: '203.0.113.10')

    async def failed_limiter(*_args, **_kwargs):
        raise main.abuse.AbuseProtectionUnavailable('sensitive internal text')

    monkeypatch.setattr(main.abuse, 'reserve_rate_limit', failed_limiter)
    assess = AsyncMock()
    monkeypatch.setattr(main, 'assess', assess)
    with pytest.raises(HTTPException) as caught:
        asyncio.run(main.scan(ScanRequest(target='https://example.test', authorization_confirmed=True), _request()))
    assert caught.value.status_code == 503
    assert 'sensitive internal text' not in caught.value.detail
    assess.assert_not_awaited()


def test_hosted_scan_rejects_when_global_concurrency_is_full(monkeypatch):
    from unittest.mock import AsyncMock

    monkeypatch.setenv('VERCEL', '1')
    monkeypatch.setenv('UNISHIELD_PUBLIC_SCANNING_ENABLED', '1')
    monkeypatch.setenv('UPSTASH_REDIS_REST_URL', 'https://demo.upstash.io')
    monkeypatch.setenv('UPSTASH_REDIS_REST_TOKEN', 'not-a-real-test-token')
    monkeypatch.setattr(main.abuse, 'client_ip_for_request', lambda _request, **_kwargs: '203.0.113.10')
    monkeypatch.setattr(main.abuse, 'reserve_rate_limit', AsyncMock(return_value=True))
    monkeypatch.setattr(main.abuse, 'acquire_concurrency', AsyncMock(return_value=None))
    assess = AsyncMock()
    monkeypatch.setattr(main, 'assess', assess)
    with pytest.raises(HTTPException) as caught:
        asyncio.run(main.scan(ScanRequest(target='https://example.test', authorization_confirmed=True), _request()))
    assert caught.value.status_code == 429
    assess.assert_not_awaited()


def test_scan_route_maps_deadline_to_gateway_timeout(monkeypatch):
    async def timed_out(_target):
        raise engine.ScanDeadlineExceeded('private internal message')

    monkeypatch.setattr(main, 'assess', timed_out)
    monkeypatch.delenv('VERCEL', raising=False)
    monkeypatch.delenv('VERCEL_ENV', raising=False)
    monkeypatch.delenv('ENVIRONMENT', raising=False)
    monkeypatch.delenv('ENV', raising=False)
    with pytest.raises(HTTPException) as caught:
        asyncio.run(main.scan(ScanRequest(target='https://example.test', authorization_confirmed=True), _request()))
    assert caught.value.status_code == 504
    assert 'private internal message' not in caught.value.detail
