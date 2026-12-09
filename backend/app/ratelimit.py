"""Tiny in-memory login-failure limiter (per process; see docs/KNOWN_LIMITATIONS.md)."""

import time
from collections import defaultdict

from fastapi import HTTPException, Request

from app.config import get_settings

MAX_FAILURES = 5
WINDOW_SECONDS = 15 * 60
_MAX_KEYS = 10_000

_failures: dict[tuple[str, str], list[float]] = defaultdict(list)


def client_ip(request: Request) -> str:
    """Real client address for throttling.

    X-Forwarded-For is honoured only when the direct peer is a configured trusted proxy, and then the
    rightmost entry (appended by that proxy) is used, so a client cannot choose its own key by sending
    the header. Without this, every request arrives from the proxy and one attacker would lock an
    account for everybody.
    """
    peer = request.client.host if request.client else "unknown"
    trusted = {h.strip() for h in get_settings().trusted_proxies.split(",") if h.strip()}
    if peer in trusted:
        forwarded = request.headers.get("x-forwarded-for", "")
        parts = [x.strip() for x in forwarded.split(",") if x.strip()]
        if parts:
            return parts[-1][:64]
    return peer


def _recent(key: tuple[str, str]) -> list[float]:
    cutoff = time.monotonic() - WINDOW_SECONDS
    kept = [t for t in _failures[key] if t > cutoff]
    _failures[key] = kept
    return kept


def check(key: tuple[str, str]) -> None:
    recent = _recent(key)
    if len(recent) >= MAX_FAILURES:
        retry = int(WINDOW_SECONDS - (time.monotonic() - recent[0])) + 1
        raise HTTPException(
            status_code=429,
            detail="Too many failed sign-in attempts. Try again later.",
            headers={"Retry-After": str(retry)},
        )


def record_failure(key: tuple[str, str]) -> None:
    if len(_failures) > _MAX_KEYS:
        _failures.clear()
    _recent(key).append(time.monotonic())


def reset(key: tuple[str, str]) -> None:
    _failures.pop(key, None)


def clear_all() -> None:
    _failures.clear()
