"""
Simple in-memory rate limiting for POST /api/* (Phase 4). Process-local only.
"""
from __future__ import annotations

import time
from collections import defaultdict
from typing import Callable

from starlette.requests import Request

_timestamps: dict[str, list[float]] = defaultdict(list)


def _client_ip(request: Request) -> str:
    return (
        request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        or (request.client.host if request.client else "")
        or "unknown"
    )


def rate_limit_exceeded(
    request: Request,
    *,
    max_per_minute: int,
    path_prefix: str = "/api/",
) -> bool:
    """Return True if this request should be rejected (429)."""
    if max_per_minute <= 0:
        return False
    if request.method != "POST" or not request.url.path.startswith(path_prefix):
        return False

    now = time.monotonic()
    window = 60.0
    key = _client_ip(request)
    bucket = _timestamps[key]
    cutoff = now - window
    while bucket and bucket[0] < cutoff:
        bucket.pop(0)
    if len(bucket) >= max_per_minute:
        return True
    bucket.append(now)
    return False


def clear_rate_limit_state_for_tests():
    _timestamps.clear()
