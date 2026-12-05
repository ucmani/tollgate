import threading
import time

def refill(tokens: float, last: float, now: float, rate: float, capacity: float) -> float:
    elapsed = now - last
    earned = elapsed * rate
    return min (capacity, tokens + earned)

class TokenBucketLimiter:
    def __init__(self  ):
        self._buckets = {}
        self._lock = threading.Lock()

    def allow(self, owner: str, limit: int, now: float | None = None) -> tuple[bool, float]:
        now = now if now is not None else time.monotonic()
        if limit <= 0:
            return (False, 60.0)
        capacity = limit
        rate = limit / 60
        with self._lock:
            if owner not in self._buckets:
                self._buckets[owner] = [capacity, now]
            tokens, last = self._buckets[owner]
            tokens = refill(tokens, last, now, rate, capacity)

            if tokens >= 1:
                self._buckets[owner] = [tokens - 1, now]
                return (True, 0.0)
            else:
                self._buckets[owner] = [tokens, now]
                wait = (1 - tokens) / rate
                return (False, wait)

    def reset(self):
        with self._lock:
            self._buckets.clear()

