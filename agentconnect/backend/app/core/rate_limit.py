"""Fixed-window rate limiting backed by Redis with an in-memory fallback."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from dataclasses import dataclass

import redis


@dataclass
class RateLimitResult:
    allowed: bool
    limit: int
    remaining: int
    retry_after: int


class MemoryRateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_seconds: int) -> RateLimitResult:
        now = time.monotonic()
        hits = self._hits[key]
        while hits and hits[0] <= now - window_seconds:
            hits.popleft()
        if len(hits) >= limit:
            retry_after = max(1, int(window_seconds - (now - hits[0])) + 1)
            return RateLimitResult(False, limit, 0, retry_after)
        hits.append(now)
        return RateLimitResult(True, limit, limit - len(hits), 0)


class RedisRateLimiter:
    def __init__(self, client: redis.Redis) -> None:
        self._client = client

    def check(self, key: str, limit: int, window_seconds: int) -> RateLimitResult:
        redis_key = f"ratelimit:{key}"
        pipe = self._client.pipeline()
        pipe.incr(redis_key)
        pipe.ttl(redis_key)
        count, ttl = pipe.execute()
        if ttl <= 0:
            self._client.expire(redis_key, window_seconds)
            ttl = window_seconds
        if count > limit:
            return RateLimitResult(False, limit, 0, max(1, ttl))
        return RateLimitResult(True, limit, max(0, limit - count), 0)


class RateLimiter:
    """Facade that uses Redis when available and degrades to memory otherwise."""

    def __init__(self, redis_url: str | None = None) -> None:
        self._redis_url = redis_url
        self._memory = MemoryRateLimiter()
        self._redis: RedisRateLimiter | None = None
        self._redis_failed = False

    def _get_backend(self):
        if self._redis_failed or not self._redis_url:
            return self._memory
        if self._redis is None:
            try:
                client = redis.Redis.from_url(
                    self._redis_url, socket_connect_timeout=1, socket_timeout=1
                )
                client.ping()
                self._redis = RedisRateLimiter(client)
            except Exception:  # pragma: no cover - environment dependent
                self._redis_failed = True
                return self._memory
        return self._redis

    def check(self, key: str, limit: int, window_seconds: int) -> RateLimitResult:
        return self._get_backend().check(key, limit, window_seconds)
