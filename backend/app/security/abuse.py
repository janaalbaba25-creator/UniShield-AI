"""Shared abuse controls for public serverless scan requests.

Hosted scans use Upstash Redis REST and fail closed if it is not configured or
unavailable. Local development retains a process-local limiter only.
"""

from __future__ import annotations

import hashlib
import os
import time
from urllib.parse import urlsplit
from uuid import uuid4

import httpx


RATE_LIMIT_SCRIPT = """
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local maximum = tonumber(ARGV[3])
local member = ARGV[4]
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - window)
local count = redis.call('ZCARD', KEYS[1])
if count >= maximum then return 0 end
redis.call('ZADD', KEYS[1], now, member)
redis.call('PEXPIRE', KEYS[1], window)
return 1
""".strip()

ACQUIRE_CONCURRENCY_SCRIPT = """
local now = tonumber(ARGV[1])
local lease = tonumber(ARGV[2])
local maximum = tonumber(ARGV[3])
local member = ARGV[4]
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now)
if redis.call('ZCARD', KEYS[1]) >= maximum then return 0 end
redis.call('ZADD', KEYS[1], now + lease, member)
redis.call('PEXPIRE', KEYS[1], lease)
return 1
""".strip()

RELEASE_CONCURRENCY_SCRIPT = "redis.call('ZREM', KEYS[1], ARGV[1]); return 1"


class AbuseProtectionUnavailable(RuntimeError):
    """The shared protection store is missing or could not be used."""


def shared_store_configured() -> bool:
    return bool(os.getenv("UPSTASH_REDIS_REST_URL") and os.getenv("UPSTASH_REDIS_REST_TOKEN"))


def _redis_endpoint() -> tuple[str, str]:
    raw_url = os.getenv("UPSTASH_REDIS_REST_URL", "").strip()
    token = os.getenv("UPSTASH_REDIS_REST_TOKEN", "").strip()
    try:
        parsed = urlsplit(raw_url)
        port = parsed.port
    except ValueError as exc:
        raise AbuseProtectionUnavailable("Shared scan protection is not configured safely") from exc
    if (
        not token
        or parsed.scheme != "https"
        or not parsed.hostname
        or not parsed.hostname.lower().endswith(".upstash.io")
        or parsed.username
        or parsed.password
        or port not in (None, 443)
        or parsed.query
        or parsed.fragment
        or parsed.path not in ("", "/")
    ):
        raise AbuseProtectionUnavailable("Shared scan protection is not configured safely")
    return raw_url.rstrip("/"), token


async def _eval(script: str, key: str, *arguments: str) -> int:
    endpoint, token = _redis_endpoint()
    payload = ["EVAL", script, "1", key, *arguments]
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(3.0), follow_redirects=False, trust_env=False) as client:
            response = await client.post(
                endpoint,
                headers={"Authorization": f"Bearer {token}"},
                json=payload,
            )
        response.raise_for_status()
        result = response.json().get("result")
        if result not in (0, 1, "0", "1"):
            raise AbuseProtectionUnavailable("Shared scan protection returned an invalid response")
        return int(result)
    except AbuseProtectionUnavailable:
        raise
    except (httpx.HTTPError, ValueError, TypeError, AttributeError) as exc:
        # Never include the endpoint, bearer token, response body, or raw error.
        raise AbuseProtectionUnavailable("Shared scan protection is unavailable") from exc


def client_ip_for_request(request, *, require_vercel_header: bool = False) -> str:
    """Extract a single client IP; Vercel overwrites x-forwarded-for at ingress."""
    if require_vercel_header:
        if os.getenv("VERCEL") != "1":
            raise AbuseProtectionUnavailable("A trusted client IP could not be determined")
        forwarded = request.headers.get("x-forwarded-for", "").strip()
        # Reject ambiguous lists instead of guessing which proxy element is safe.
        value = forwarded if forwarded and "," not in forwarded else ""
    else:
        value = request.client.host if request.client else ""
    try:
        import ipaddress

        return str(ipaddress.ip_address(value))
    except ValueError as exc:
        raise AbuseProtectionUnavailable("A trusted client IP could not be determined") from exc


def rate_limit_key(client_ip: str) -> str:
    # Keep raw client addresses out of Redis keys and operational logs.
    digest = hashlib.sha256(client_ip.encode("ascii")).hexdigest()
    return f"unishield:v1:scan-rate:{digest}"


async def reserve_rate_limit(client_ip: str, *, maximum: int = 3, window_seconds: int = 600) -> bool:
    now_ms = str(time.time_ns() // 1_000_000)
    return bool(await _eval(
        RATE_LIMIT_SCRIPT,
        rate_limit_key(client_ip),
        now_ms,
        str(window_seconds * 1000),
        str(maximum),
        uuid4().hex,
    ))


async def acquire_concurrency(*, maximum: int = 3, lease_seconds: int = 75) -> str | None:
    member = uuid4().hex
    now_ms = str(time.time_ns() // 1_000_000)
    acquired = await _eval(
        ACQUIRE_CONCURRENCY_SCRIPT,
        "unishield:v1:scan-concurrency",
        now_ms,
        str(lease_seconds * 1000),
        str(maximum),
        member,
    )
    return member if acquired else None


async def release_concurrency(member: str) -> None:
    await _eval(RELEASE_CONCURRENCY_SCRIPT, "unishield:v1:scan-concurrency", member)
