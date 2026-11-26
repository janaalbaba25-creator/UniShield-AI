import asyncio

import pytest
from starlette.requests import Request

from app.security import abuse


def _request(headers=(), client=('127.0.0.1', 12345)):
    return Request({
        'type': 'http', 'asgi': {'version': '3.0'}, 'http_version': '1.1',
        'method': 'POST', 'scheme': 'https', 'path': '/api/scan',
        'raw_path': b'/api/scan', 'query_string': b'', 'headers': list(headers),
        'client': client, 'server': ('vercel', 443),
    })


@pytest.mark.parametrize('address', ['127.0.0.1', '::1', '203.0.113.12'])
def test_local_request_uses_asgi_client_address(monkeypatch, address):
    monkeypatch.delenv('VERCEL', raising=False)
    assert abuse.client_ip_for_request(_request(client=(address, 12345))) == address


def test_vercel_request_uses_platform_overwritten_forwarded_for(monkeypatch):
    monkeypatch.setenv('VERCEL', '1')
    request = _request(headers=[(b'x-forwarded-for', b'198.51.100.8')])
    assert abuse.client_ip_for_request(request, require_vercel_header=True) == '198.51.100.8'


def test_vercel_request_rejects_missing_or_ambiguous_client_ip(monkeypatch):
    monkeypatch.setenv('VERCEL', '1')
    for headers in ([], [(b'x-forwarded-for', b'198.51.100.8, 10.0.0.1')]):
        with pytest.raises(abuse.AbuseProtectionUnavailable):
            abuse.client_ip_for_request(_request(headers=headers), require_vercel_header=True)


def test_hosted_ip_limit_fails_closed_outside_vercel(monkeypatch):
    monkeypatch.delenv('VERCEL', raising=False)
    with pytest.raises(abuse.AbuseProtectionUnavailable):
        abuse.client_ip_for_request(_request(), require_vercel_header=True)


def test_rate_limit_key_does_not_contain_raw_ip():
    key = abuse.rate_limit_key('198.51.100.8')
    assert key.startswith('unishield:v1:scan-rate:')
    assert '198.51.100.8' not in key


def test_upstash_endpoint_must_be_https_and_upstash_host(monkeypatch):
    monkeypatch.setenv('UPSTASH_REDIS_REST_TOKEN', 'test-token')
    for url in ('http://cache.upstash.io', 'https://127.0.0.1', 'https://example.test'):
        monkeypatch.setenv('UPSTASH_REDIS_REST_URL', url)
        with pytest.raises(abuse.AbuseProtectionUnavailable):
            abuse._redis_endpoint()


def test_limit_and_concurrency_helpers_use_atomic_eval(monkeypatch):
    captured = []

    async def fake_eval(script, key, *arguments):
        captured.append((script, key, arguments))
        return 1

    monkeypatch.setattr(abuse, '_eval', fake_eval)
    assert asyncio.run(abuse.reserve_rate_limit('198.51.100.8', maximum=3, window_seconds=600))
    lease = asyncio.run(abuse.acquire_concurrency(maximum=3, lease_seconds=75))
    asyncio.run(abuse.release_concurrency(lease))

    assert captured[0][0] == abuse.RATE_LIMIT_SCRIPT
    assert captured[0][1] == abuse.rate_limit_key('198.51.100.8')
    assert captured[0][2][1:3] == ('600000', '3')
    assert captured[1][0] == abuse.ACQUIRE_CONCURRENCY_SCRIPT
    assert captured[1][1] == 'unishield:v1:scan-concurrency'
    assert captured[1][2][1:3] == ('75000', '3')
    assert captured[2][0] == abuse.RELEASE_CONCURRENCY_SCRIPT


def test_distributed_scripts_use_atomic_sorted_set_operations():
    assert "ZREMRANGEBYSCORE" in abuse.RATE_LIMIT_SCRIPT
    assert "ZADD" in abuse.RATE_LIMIT_SCRIPT
    assert "ZCARD" in abuse.RATE_LIMIT_SCRIPT
    assert "ZREMRANGEBYSCORE" in abuse.ACQUIRE_CONCURRENCY_SCRIPT
    assert "ZADD" in abuse.ACQUIRE_CONCURRENCY_SCRIPT
    assert "ZCARD" in abuse.ACQUIRE_CONCURRENCY_SCRIPT
    assert "ZREM" in abuse.RELEASE_CONCURRENCY_SCRIPT
