"""Simple in-memory IP rate limits for auth POSTs (single-process)."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from threading import Lock

# path -> (max_requests, window_seconds)
AUTH_LIMITS: dict[str, tuple[int, int]] = {
    "/login": (20, 60),
    "/login/2fa": (20, 60),
    "/register": (10, 60),
    "/forgot-password": (8, 60),
    "/reset-password": (10, 60),
    "/verify-email/resend": (5, 60),
}

_lock = Lock()
_hits: dict[str, deque[float]] = defaultdict(deque)


def client_ip(headers_get, client_host: str | None) -> str:
    forwarded = (headers_get("x-forwarded-for") or "").split(",")[0].strip()
    if forwarded:
        return forwarded
    return client_host or "unknown"


def allow(path: str, ip: str, *, now: float | None = None) -> bool:
    limit = AUTH_LIMITS.get(path)
    if not limit:
        return True
    max_n, window = limit
    return allow_key(f"{path}|{ip}", max_n, window, now=now)


def allow_key(key: str, max_n: int, window: int, *, now: float | None = None) -> bool:
    ts = now if now is not None else time.monotonic()
    with _lock:
        q = _hits[key]
        cutoff = ts - window
        while q and q[0] < cutoff:
            q.popleft()
        if len(q) >= max_n:
            return False
        q.append(ts)
        return True
