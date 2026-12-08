"""Tiny in-memory login-failure limiter (per process; see docs/KNOWN_LIMITATIONS.md)."""

import time
from collections import defaultdict

from fastapi import HTTPException

MAX_FAILURES = 5
WINDOW_SECONDS = 15 * 60
_MAX_KEYS = 10_000

_failures: dict[tuple[str, str], list[float]] = defaultdict(list)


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
