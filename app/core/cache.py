import json
from typing import Any, Optional

import redis

from app.config import settings

_redis_client: Optional[redis.Redis] = None


def get_redis() -> redis.Redis:
    """Lazily create a singleton Redis client."""
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            db=settings.REDIS_DB,
            decode_responses=True,
            socket_connect_timeout=2,
        )
    return _redis_client


class Cache:
    """Thin caching helper. Falls back to a no-op if Redis is unreachable,
    so the API keeps working (just without the speed-up) in environments
    where Redis isn't running (e.g. quick local testing)."""

    @staticmethod
    def get(key: str) -> Optional[Any]:
        try:
            raw = get_redis().get(key)
            return json.loads(raw) if raw is not None else None
        except Exception:
            return None

    @staticmethod
    def set(key: str, value: Any, ttl_seconds: int = 300) -> None:
        try:
            get_redis().set(key, json.dumps(value), ex=ttl_seconds)
        except Exception:
            pass

    @staticmethod
    def delete(key: str) -> None:
        try:
            get_redis().delete(key)
        except Exception:
            pass

    @staticmethod
    def delete_prefix(prefix: str) -> None:
        try:
            r = get_redis()
            for k in r.scan_iter(f"{prefix}*"):
                r.delete(k)
        except Exception:
            pass
