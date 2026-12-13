"""Redis-backed queue with an in-memory fallback for development and tests.

The queue supports immediate delivery and delayed retries (used for webhook
exponential backoff). Workers are at-least-once; all consumers are idempotent.
"""

from __future__ import annotations

import heapq
import itertools
import json
import logging
import time
from collections import deque
from typing import Any

import redis

from app.core.config import settings

logger = logging.getLogger(__name__)

NOTIFICATION_QUEUE = "notifications"
RESPONSE_QUEUE = "responses"


class BaseQueue:
    def enqueue(self, queue: str, payload: dict[str, Any]) -> None:  # pragma: no cover
        raise NotImplementedError

    def dequeue(self, queue: str, timeout: int = 2) -> dict[str, Any] | None:  # pragma: no cover
        raise NotImplementedError

    def schedule(self, queue: str, payload: dict[str, Any], delay_seconds: float) -> None:  # pragma: no cover
        raise NotImplementedError

    def process_due(self) -> int:  # pragma: no cover
        raise NotImplementedError


class MemoryQueue(BaseQueue):
    def __init__(self) -> None:
        self._items: dict[str, deque[str]] = {}
        self._delayed: list[tuple[float, int, str, str]] = []
        self._counter = itertools.count()

    def enqueue(self, queue: str, payload: dict[str, Any]) -> None:
        self._items.setdefault(queue, deque()).append(json.dumps(payload))

    def dequeue(self, queue: str, timeout: int = 2) -> dict[str, Any] | None:
        self.process_due()
        items = self._items.setdefault(queue, deque())
        if items:
            return json.loads(items.popleft())
        return None

    def schedule(self, queue: str, payload: dict[str, Any], delay_seconds: float) -> None:
        heapq.heappush(
            self._delayed,
            (time.monotonic() + delay_seconds, next(self._counter), queue, json.dumps(payload)),
        )

    def process_due(self) -> int:
        now = time.monotonic()
        moved = 0
        while self._delayed and self._delayed[0][0] <= now:
            _, _, queue, payload = heapq.heappop(self._delayed)
            self._items.setdefault(queue, deque()).append(payload)
            moved += 1
        return moved


class RedisQueue(BaseQueue):
    def __init__(self, client: redis.Redis) -> None:
        self._client = client

    def _list_key(self, queue: str) -> str:
        return f"queue:{queue}"

    def _delayed_key(self, queue: str) -> str:
        return f"queue:{queue}:delayed"

    def enqueue(self, queue: str, payload: dict[str, Any]) -> None:
        self._client.lpush(self._list_key(queue), json.dumps(payload))

    def dequeue(self, queue: str, timeout: int = 2) -> dict[str, Any] | None:
        self.process_due()
        item = self._client.brpop(self._list_key(queue), timeout=timeout)
        if not item:
            return None
        return json.loads(item[1])

    def schedule(self, queue: str, payload: dict[str, Any], delay_seconds: float) -> None:
        due_at = time.time() + delay_seconds
        self._client.zadd(self._delayed_key(queue), {json.dumps(payload): due_at})

    def process_due(self) -> int:
        moved = 0
        now = time.time()
        for queue in (NOTIFICATION_QUEUE, RESPONSE_QUEUE):
            key = self._delayed_key(queue)
            due = self._client.zrangebyscore(key, 0, now, start=0, num=50)
            for payload in due:
                if self._client.zrem(key, payload):
                    self._client.lpush(self._list_key(queue), payload)
                    moved += 1
        return moved


class Queue:
    """Facade that automatically selects Redis or the in-memory backend."""

    def __init__(self) -> None:
        self._redis: RedisQueue | None = None
        self._memory = MemoryQueue()
        self._use_redis = False
        self._initialised = False

    def _init(self) -> None:
        if self._initialised:
            return
        self._initialised = True
        if settings.QUEUE_BACKEND == "memory":
            return
        try:
            client = redis.Redis.from_url(
                settings.REDIS_URL, socket_connect_timeout=1, socket_timeout=1
            )
            client.ping()
            self._redis = RedisQueue(client)
            self._use_redis = True
            logger.info("Connected to Redis queue at %s", settings.REDIS_URL)
        except Exception as exc:
            if settings.QUEUE_BACKEND == "redis":
                raise
            logger.warning("Redis unavailable (%s); using in-memory queue", exc)

    def enqueue(self, queue: str, payload: dict[str, Any]) -> None:
        self._init()
        backend = self._redis if self._use_redis else self._memory
        backend.enqueue(queue, payload)

    def dequeue(self, queue: str, timeout: int = 2) -> dict[str, Any] | None:
        self._init()
        backend = self._redis if self._use_redis else self._memory
        return backend.dequeue(queue, timeout)

    def schedule(self, queue: str, payload: dict[str, Any], delay_seconds: float) -> None:
        self._init()
        backend = self._redis if self._use_redis else self._memory
        backend.schedule(queue, payload, delay_seconds)

    def process_due(self) -> int:
        self._init()
        backend = self._redis if self._use_redis else self._memory
        return backend.process_due()

    @property
    def backend_name(self) -> str:
        self._init()
        return "redis" if self._use_redis else "memory"

    def reset(self) -> None:
        self._redis = None
        self._memory = MemoryQueue()
        self._use_redis = False
        self._initialised = False


_queue = Queue()


def get_queue() -> Queue:
    return _queue
