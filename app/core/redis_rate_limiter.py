"""Redis-backed token bucket shared by workers and application instances."""

import hashlib
import math

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.rate_limiter import RateLimitResult, RateLimiterUnavailableError


_CONSUME_TOKEN_SCRIPT = """
local key = KEYS[1]
local capacity = tonumber(ARGV[1])
local refill_per_second = tonumber(ARGV[2])
local ttl_seconds = tonumber(ARGV[3])

local redis_time = redis.call('TIME')
local now = tonumber(redis_time[1]) + tonumber(redis_time[2]) / 1000000
local tokens = tonumber(redis.call('HGET', key, 'tokens'))
local updated_at = tonumber(redis.call('HGET', key, 'updated_at'))

if tokens == nil or updated_at == nil then
    tokens = capacity
    updated_at = now
end

local elapsed = math.max(0, now - updated_at)
tokens = math.min(capacity, tokens + elapsed * refill_per_second)
local allowed = 0
if tokens >= 1 then
    tokens = tokens - 1
    allowed = 1
end

local retry_after = 0
if allowed == 0 then
    retry_after = math.max(1, math.ceil((1 - tokens) / refill_per_second))
end

redis.call('HSET', key, 'tokens', tokens, 'updated_at', now)
redis.call('EXPIRE', key, ttl_seconds)
return {allowed, math.floor(tokens), retry_after}
"""


class RedisTokenBucketRateLimiter:
    """Atomic token bucket implementation backed by Redis and Lua."""

    def __init__(
        self,
        *,
        redis_url: str,
        capacity: int,
        refill_tokens: int,
        refill_period_seconds: int,
        idle_ttl_seconds: int,
        key_prefix: str = "fastapi-auth:rate-limit",
        max_connections: int = 100,
        timeout_seconds: float = 1.0,
    ) -> None:
        if not redis_url:
            raise ValueError("RATE_LIMIT_REDIS_URL is required for the Redis backend")
        if min(
            capacity,
            refill_tokens,
            refill_period_seconds,
            idle_ttl_seconds,
            max_connections,
        ) < 1 or timeout_seconds <= 0:
            raise ValueError("Redis rate limiter settings must be positive")

        self.capacity = capacity
        self._refill_per_second = refill_tokens / refill_period_seconds
        self._idle_ttl_seconds = max(
            idle_ttl_seconds,
            math.ceil(capacity / self._refill_per_second),
        )
        self._key_prefix = key_prefix.rstrip(":")
        self._redis = Redis.from_url(
            redis_url,
            decode_responses=True,
            max_connections=max_connections,
            socket_connect_timeout=timeout_seconds,
            socket_timeout=timeout_seconds,
            health_check_interval=30,
        )
        self._consume_script = self._redis.register_script(
            _CONSUME_TOKEN_SCRIPT
        )

    async def consume(self, key: str) -> RateLimitResult:
        """Run refill, token consumption, and expiry as one Redis operation."""
        key_digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
        redis_key = f"{self._key_prefix}:{{{key_digest}}}"
        try:
            allowed, remaining, retry_after = await self._consume_script(
                # keys=[redis_key],
                args=[
                    self.capacity,
                    self._refill_per_second,
                    self._idle_ttl_seconds,
                ],
            )
        except RedisError as exc:
            raise RateLimiterUnavailableError(
                "Redis rate limiter is unavailable"
            ) from exc

        return RateLimitResult(
            allowed=bool(int(allowed)),
            limit=self.capacity,
            remaining=int(remaining),
            retry_after=int(retry_after),
        )

    async def check_health(self) -> None:
        try:
            await self._redis.ping()
        except RedisError as exc:
            raise RateLimiterUnavailableError(
                "Redis rate limiter is unavailable"
            ) from exc

    async def close(self) -> None:
        await self._redis.aclose()
