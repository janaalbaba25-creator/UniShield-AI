"""Best-effort, process-local abuse controls for anonymous scans.

State is bounded and disappears when a serverless instance is recycled. Vercel
Firewall must provide the edge rate limit before hosted public scanning is
enabled; these controls are supplemental and are not shared or durable.
"""

from __future__ import annotations

import ipaddress
import os
import threading
import time
from collections import OrderedDict, deque
from uuid import uuid4


class AbuseProtectionUnavailable(RuntimeError):
    """A trustworthy client address or local guard state is unavailable."""


_LOCK = threading.Lock()
_HISTORY: OrderedDict[str, deque[float]] = OrderedDict()
_LEASES: dict[str, float] = {}
_MAX_CLIENTS = 2048


def client_ip_for_request(request, *, require_vercel_header: bool = False) -> str:
    """Return one parsed client address; never trust forwarding headers locally."""
    if require_vercel_header:
        if os.getenv("VERCEL") != "1":
            raise AbuseProtectionUnavailable("A trusted client IP could not be determined")
        value = request.headers.get("x-forwarded-for", "").strip()
        if not value or "," in value:
            raise AbuseProtectionUnavailable("A trusted client IP could not be determined")
    else:
        value = request.client.host if request.client else ""
    try:
        return str(ipaddress.ip_address(value))
    except ValueError as exc:
        raise AbuseProtectionUnavailable("A trusted client IP could not be determined") from exc


def reserve_rate_limit(client_ip: str, *, maximum: int = 3, window_seconds: int = 600) -> bool:
    """Reserve one request in this process only; not a distributed rate limit."""
    if maximum < 1 or window_seconds < 1:
        raise ValueError("Rate-limit bounds must be positive")
    try:
        key = str(ipaddress.ip_address(client_ip))
    except ValueError as exc:
        raise AbuseProtectionUnavailable("A trusted client IP could not be determined") from exc
    now = time.monotonic()
    with _LOCK:
        history = _HISTORY.get(key)
        if history is None:
            history = deque()
            _HISTORY[key] = history
        while history and now - history[0] >= window_seconds:
            history.popleft()
        _HISTORY.move_to_end(key)
        while len(_HISTORY) > _MAX_CLIENTS:
            _HISTORY.popitem(last=False)
        if len(history) >= maximum:
            return False
        history.append(now)
        return True


def acquire_concurrency(*, maximum: int = 2, lease_seconds: int = 70) -> str | None:
    """Acquire an expiring in-process scan slot; state is instance-local."""
    if maximum < 1 or lease_seconds < 1:
        raise ValueError("Concurrency bounds must be positive")
    now = time.monotonic()
    with _LOCK:
        expired = [token for token, expiry in _LEASES.items() if expiry <= now]
        for token in expired:
            _LEASES.pop(token, None)
        if len(_LEASES) >= maximum:
            return None
        token = uuid4().hex
        _LEASES[token] = now + lease_seconds
        return token


def release_concurrency(token: str) -> None:
    with _LOCK:
        _LEASES.pop(token, None)


def reset_state() -> None:
    """Reset process-local state for isolated automated tests."""
    with _LOCK:
        _HISTORY.clear()
        _LEASES.clear()
