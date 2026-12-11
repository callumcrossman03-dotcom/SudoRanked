"""
Limits on how often one person can do something, kept in this server's memory.

That is enough for the single server this project runs as. With several servers
behind one address each would keep its own count, so a shared store (such as
Redis) would be needed then. Counts are lost when the server restarts.
"""

import math
import os
import threading
import time
from collections import deque

from fastapi import HTTPException, Request

MAX_KEYS = 10_000  # bounds memory if someone sends requests under endless different names


class AttemptLimiter:
    """Allows `limit` events per `window` seconds for each key."""

    def __init__(self, limit: int, window: float, clock=time.monotonic):
        self.limit = limit
        self.window = window
        self.clock = clock
        self._events: dict = {}
        self._lock = threading.Lock()

    def _recent(self, key, now):
        events = self._events.get(key)
        if events is None:
            return None
        while events and now - events[0] >= self.window:
            events.popleft()
        if not events:
            del self._events[key]
            return None
        return events

    def wait_time(self, key) -> float:
        """Seconds until `key` may act again; 0 if it may act now."""
        with self._lock:
            now = self.clock()
            events = self._recent(key, now)
            if events is None or len(events) < self.limit:
                return 0.0
            return self.window - (now - events[0])

    def record(self, key) -> None:
        with self._lock:
            now = self.clock()
            if self._recent(key, now) is None:
                if len(self._events) >= MAX_KEYS:
                    self._make_room(now)
                self._events[key] = deque()
            self._events[key].append(now)

    def clear(self, key) -> None:
        with self._lock:
            self._events.pop(key, None)

    def reset(self) -> None:
        with self._lock:
            self._events.clear()

    def _make_room(self, now) -> None:
        for key in list(self._events):
            self._recent(key, now)
        while len(self._events) >= MAX_KEYS:  # still full: forget the oldest
            self._events.pop(next(iter(self._events)))


def minutes_text(seconds: float) -> str:
    minutes = max(1, math.ceil(seconds / 60))
    return f"{minutes} minute" + ("" if minutes == 1 else "s")


def refuse(seconds: float, what: str) -> HTTPException:
    return HTTPException(
        status_code=429,
        detail=f"Too many {what}. Try again in {minutes_text(seconds)}.",
        headers={"Retry-After": str(max(1, math.ceil(seconds)))},
    )


def client_address(request: Request) -> str:
    """
    Who is asking. Behind a hosting service's proxy every request appears to come
    from the proxy, so set SUDORANK_TRUST_PROXY=1 there to use the address the
    proxy added (the last entry of X-Forwarded-For). Never set it without a proxy:
    anyone could then claim to be somebody else.
    """
    if os.environ.get("SUDORANK_TRUST_PROXY") == "1":
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


# 5 wrong passwords per account per person, 100 wrong passwords per person overall,
# every 15 minutes; 30 new practice puzzles per player per minute.
LOGIN_BY_NAME = AttemptLimiter(limit=5, window=15 * 60)
LOGIN_BY_ADDRESS = AttemptLimiter(limit=100, window=15 * 60)
PRACTICE_CREATE = AttemptLimiter(limit=30, window=60)


def reset_all() -> None:
    for limiter in (LOGIN_BY_NAME, LOGIN_BY_ADDRESS, PRACTICE_CREATE):
        limiter.reset()
