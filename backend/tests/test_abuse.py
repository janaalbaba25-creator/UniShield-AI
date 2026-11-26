import pytest

from app.security import abuse
from starlette.requests import Request


def _request(headers=(), client=('127.0.0.1', 12345)):
    return Request({
        'type': 'http', 'asgi': {'version': '3.0'}, 'http_version': '1.1',
        'method': 'POST', 'scheme': 'https', 'path': '/api/scan',
        'raw_path': b'/api/scan', 'query_string': b'', 'headers': list(headers),
        'client': client, 'server': ('vercel', 443),
    })


def test_local_ip_comes_from_asgi_client_not_forwarded_header():
    request = _request(headers=[(b'x-forwarded-for', b'203.0.113.1')])
    assert abuse.client_ip_for_request(request) == '127.0.0.1'


def test_vercel_request_uses_one_valid_forwarded_address(monkeypatch):
    monkeypatch.setenv('VERCEL', '1')
    request = _request(headers=[(b'x-forwarded-for', b'198.51.100.8')])
    assert abuse.client_ip_for_request(request, require_vercel_header=True) == '198.51.100.8'


@pytest.mark.parametrize('headers', [[], [(b'x-forwarded-for', b'198.51.100.8, 10.0.0.1')], [(b'x-forwarded-for', b'not-an-ip')]])
def test_vercel_request_rejects_missing_ambiguous_or_invalid_ip(monkeypatch, headers):
    monkeypatch.setenv('VERCEL', '1')
    with pytest.raises(abuse.AbuseProtectionUnavailable):
        abuse.client_ip_for_request(_request(headers=headers), require_vercel_header=True)


def test_hosted_ip_limit_fails_closed_outside_vercel(monkeypatch):
    monkeypatch.delenv('VERCEL', raising=False)
    with pytest.raises(abuse.AbuseProtectionUnavailable):
        abuse.client_ip_for_request(_request(), require_vercel_header=True)


def test_process_local_rate_limit_enforces_window_and_is_not_upstash(monkeypatch):
    monkeypatch.delenv('UPSTASH_REDIS_REST_URL', raising=False)
    monkeypatch.delenv('UPSTASH_REDIS_REST_TOKEN', raising=False)
    abuse.reset_state()
    assert abuse.reserve_rate_limit('198.51.100.8', maximum=2, window_seconds=600)
    assert abuse.reserve_rate_limit('198.51.100.8', maximum=2, window_seconds=600)
    assert not abuse.reserve_rate_limit('198.51.100.8', maximum=2, window_seconds=600)


def test_concurrency_guard_caps_and_releases_process_local_leases():
    abuse.reset_state()
    first = abuse.acquire_concurrency(maximum=1, lease_seconds=30)
    assert first
    assert abuse.acquire_concurrency(maximum=1, lease_seconds=30) is None
    abuse.release_concurrency(first)
    assert abuse.acquire_concurrency(maximum=1, lease_seconds=30)
    abuse.reset_state()


def test_reset_state_clears_limiter_and_concurrency():
    abuse.reset_state()
    assert abuse.reserve_rate_limit('192.0.2.8', maximum=1, window_seconds=600)
    token = abuse.acquire_concurrency(maximum=1)
    assert token
    abuse.reset_state()
    assert abuse.reserve_rate_limit('192.0.2.8', maximum=1, window_seconds=600)
    assert abuse.acquire_concurrency(maximum=1)
    abuse.reset_state()
