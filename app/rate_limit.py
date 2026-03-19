import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, status


class LoginRateLimiter:
    def __init__(self, max_attempts: int = 5, window_seconds: int = 900):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._attempts: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _prune(self, entries: deque[float], now: float):
        cutoff = now - self.window_seconds
        while entries and entries[0] <= cutoff:
            entries.popleft()

    def check(self, key: str):
        now = time.monotonic()
        with self._lock:
            entries = self._attempts[key]
            self._prune(entries, now)
            if len(entries) >= self.max_attempts:
                retry_after = max(1, int(self.window_seconds - (now - entries[0])))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many failed login attempts. Try again later.",
                    headers={"Retry-After": str(retry_after)},
                )

    def record_failure(self, key: str):
        now = time.monotonic()
        with self._lock:
            entries = self._attempts[key]
            self._prune(entries, now)
            entries.append(now)

    def reset(self, key: str):
        with self._lock:
            self._attempts.pop(key, None)


login_rate_limiter = LoginRateLimiter()
