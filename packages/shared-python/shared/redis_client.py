"""Async Redis client with connection pooling."""

import json
import logging
from typing import Any, List, Optional

try:
    import redis.asyncio as redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False

from .config import get_settings

LOGGER = logging.getLogger(__name__)


class RedisClient:
    """Async Redis wrapper for session memory, caching, and task queues."""

    def __init__(self, url: str = None):
        self.url = url or get_settings().redis_url
        self._client: Optional[Any] = None

    async def connect(self):
        if not REDIS_AVAILABLE:
            LOGGER.warning("Redis not installed. Running in-memory fallback.")
            self._client = _InMemoryRedis()
            return
        self._client = redis.from_url(self.url, decode_responses=True)

    async def disconnect(self):
        if self._client and hasattr(self._client, "close"):
            await self._client.close()

    async def get(self, key: str) -> Optional[str]:
        if self._client is None:
            await self.connect()
        return await self._client.get(key)

    async def set(self, key: str, value: str, ex: int = None):
        if self._client is None:
            await self.connect()
        await self._client.set(key, value, ex=ex)

    async def delete(self, key: str):
        if self._client is None:
            await self.connect()
        await self._client.delete(key)

    async def rpush(self, key: str, value: str):
        if self._client is None:
            await self.connect()
        await self._client.rpush(key, value)

    async def lrange(self, key: str, start: int, end: int) -> List[str]:
        if self._client is None:
            await self.connect()
        return await self._client.lrange(key, start, end)

    async def ltrim(self, key: str, start: int, end: int):
        if self._client is None:
            await self.connect()
        await self._client.ltrim(key, start, end)

    async def publish(self, channel: str, message: str):
        if self._client is None:
            await self.connect()
        await self._client.publish(channel, message)


class _InMemoryRedis:
    """Fallback when Redis is not available."""

    def __init__(self):
        self._store: dict = {}
        self._lists: dict = {}

    @staticmethod
    def _normalize_range(lst: list, start: int, end: int) -> tuple:
        """Normalize Redis-style (possibly negative) start/end indices.

        Redis semantics: -1 = last element; range is INCLUSIVE on both ends.
        The previous naive slicing made ltrim(-N, -1) wipe the whole list,
        which silently broke MemoryManager's in-memory fallback.
        """
        n = len(lst)
        if start < 0:
            start = max(0, n + start)
        if end < 0:
            end = n + end
        end = min(end, n - 1)
        return start, end

    async def get(self, key: str) -> Optional[str]:
        return self._store.get(key)

    async def set(self, key: str, value: str, ex: int = None):
        self._store[key] = value

    async def delete(self, key: str):
        self._store.pop(key, None)

    async def rpush(self, key: str, value: str):
        if key not in self._lists:
            self._lists[key] = []
        self._lists[key].append(value)

    async def lrange(self, key: str, start: int, end: int) -> List[str]:
        lst = self._lists.get(key, [])
        start, end = self._normalize_range(lst, start, end)
        if not lst or start > end:
            return []
        return lst[start:end + 1]

    async def ltrim(self, key: str, start: int, end: int):
        lst = self._lists.get(key, [])
        start, end = self._normalize_range(lst, start, end)
        self._lists[key] = [] if start > end else lst[start:end + 1]

    async def publish(self, channel: str, message: str):
        pass

    async def close(self):
        pass


_redis_client: Optional[RedisClient] = None


async def get_redis() -> RedisClient:
    global _redis_client
    if _redis_client is None:
        _redis_client = RedisClient()
        await _redis_client.connect()
    return _redis_client
