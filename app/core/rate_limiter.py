"""Bounded, per-process token bucket limiter for a single-worker deployment."""

import asyncio
import math
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Protocol


@dataclass(slots=True)
class _Bucket:
    tokens: float
    updated_at: float
    last_used_at: float


@dataclass(frozen=True, slots=True)
class RateLimitResult:
    allowed: bool
    limit: int
    remaining: int
    retry_after: int


class RateLimiterUnavailableError(Exception):
    """Raised when the selected shared rate-limit store is unavailable."""


class RateLimiter(Protocol):
    """Backend contract used by API middleware."""

    async def consume(self, key: str) -> RateLimitResult: ...

    async def check_health(self) -> None: ...

    async def close(self) -> None: ...


class InMemoryTokenBucketRateLimiter:
    """Concurrency-safe token buckets with bounded bucket and cleanup state."""

    def __init__(
        self,
        *,
        capacity: int = 5,
        refill_tokens: int = 5,
        refill_period_seconds: int = 60,
        idle_ttl_seconds: int = 3600,
        max_buckets: int = 100_000,
        cleanup_interval: int = 100,
        cleanup_batch_size: int = 256,
    ) -> None:
        if min(
            capacity,
            refill_tokens,
            refill_period_seconds,
            idle_ttl_seconds,
            max_buckets,
            cleanup_interval,
            cleanup_batch_size,
        ) < 1:
            raise ValueError("Rate limiter settings must all be positive")
        self.capacity = capacity
        self.refill_tokens = refill_tokens
        self.refill_period_seconds = refill_period_seconds
        self.idle_ttl_seconds = idle_ttl_seconds
        self.max_buckets = max_buckets
        self.cleanup_interval = cleanup_interval
        self.cleanup_batch_size = cleanup_batch_size
        self._refill_per_second = refill_tokens / refill_period_seconds
        self._buckets: OrderedDict[str, _Bucket] = OrderedDict()
        self._lock = asyncio.Lock()
        self._operations = 0
        self.evictions = 0

    @property
    def bucket_count(self) -> int:
        return len(self._buckets)

    async def consume(self, key: str) -> RateLimitResult:
        """Atomically refill and consume one token for ``key``."""
        now = time.monotonic()
        async with self._lock:
            self._operations += 1
            if self._operations % self.cleanup_interval == 0:
                self._remove_expired(now, self.cleanup_batch_size)

            bucket = self._buckets.get(key)
            if bucket is None:
                # Try a bounded stale-entry cleanup before refusing a new key.
                if len(self._buckets) >= self.max_buckets:
                    self._remove_expired(now, self.cleanup_batch_size)
                if len(self._buckets) >= self.max_buckets:
                    oldest = next(iter(self._buckets.values()))
                    available_in = max(
                        1,
                        math.ceil(
                            oldest.last_used_at + self.idle_ttl_seconds - now
                        ),
                    )
                    return RateLimitResult(False, self.capacity, 0, available_in)
                bucket = _Bucket(float(self.capacity), now, now)
                self._buckets[key] = bucket
            else:
                elapsed = max(0.0, now - bucket.updated_at)
                bucket.tokens = min(
                    float(self.capacity),
                    bucket.tokens + elapsed * self._refill_per_second,
                )
                bucket.updated_at = now
                bucket.last_used_at = now
                self._buckets.move_to_end(key)

            if bucket.tokens >= 1.0:
                bucket.tokens -= 1.0
                return RateLimitResult(
                    True, self.capacity, math.floor(bucket.tokens), 0
                )

            wait_seconds = (1.0 - bucket.tokens) / self._refill_per_second
            return RateLimitResult(
                False,
                self.capacity,
                0,
                max(1, math.ceil(wait_seconds)),
            )

    async def check_health(self) -> None:
        """The in-memory backend is ready as soon as it is constructed."""

    async def close(self) -> None:
        """The in-memory backend owns no external resources."""

    def _remove_expired(self, now: float, batch_size: int) -> None:
        """Remove expired LRU entries, inspecting at most ``batch_size``."""
        inspected = 0
        while self._buckets and inspected < batch_size:
            _, oldest = next(iter(self._buckets.items()))
            if now - oldest.last_used_at < self.idle_ttl_seconds:
                break
            self._buckets.popitem(last=False)
            self.evictions += 1
            inspected += 1
