"""Per-child rate limits for Milo's free-text chat (in memory, per process; see docs/AI_SAFETY.md for the limits of that)."""

import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException

_lock = threading.Lock()
_hits: dict[int, deque[float]] = defaultdict(deque)


def reset() -> None:
    with _lock:
        _hits.clear()


def check_and_record(child_id: int, per_minute: int, per_day: int, now: float | None = None) -> None:
    """Records one request, or raises 429 with Retry-After when the child has used up the minute or the day allowance."""
    t = time.time() if now is None else now
    with _lock:
        q = _hits[child_id]
        while q and q[0] < t - 86400:
            q.popleft()
        recent = [x for x in q if x >= t - 60]
        if len(q) >= per_day:
            retry = int(q[0] + 86400 - t) + 1
        elif len(recent) >= per_minute:
            retry = int(recent[0] + 60 - t) + 1
        else:
            q.append(t)
            return
    raise HTTPException(
        status_code=429,
        detail="Milo needs a rest. Please try again in a little while",
        headers={"Retry-After": str(max(retry, 1))},
    )
