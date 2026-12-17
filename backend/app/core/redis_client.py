import logging
from typing import Optional
import redis

from app.config.settings import get_settings

logger = logging.getLogger("diffsentry.redis")

_memory_fallback = None


def get_redis_client() -> redis.Redis:
    global _memory_fallback
    settings = get_settings()
    if settings.APP_ENV == "test" or _memory_fallback is not None:
        if _memory_fallback is None:
            import fakeredis
            _memory_fallback = fakeredis.FakeRedis(decode_responses=True)
        return _memory_fallback
    try:
        client = redis.Redis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
            socket_connect_timeout=1.5,
            socket_timeout=1.5,
        )
        client.ping()
        return client
    except Exception:
        if _memory_fallback is None:
            import fakeredis
            _memory_fallback = fakeredis.FakeRedis(decode_responses=True)
            if settings.APP_ENV == "production":
                logger.error("Redis connection failed in production; falling back to in-memory store.")
            else:
                logger.info("Using fakeredis in-memory fallback (local Redis unavailable).")
        return _memory_fallback


def check_redis_health() -> tuple[bool, str]:
    settings = get_settings()
    try:
        client = redis.Redis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
            socket_connect_timeout=1.5,
            socket_timeout=1.5,
        )
        if client.ping():
            return True, "redis"
    except Exception:
        pass
    return False, "unavailable"
