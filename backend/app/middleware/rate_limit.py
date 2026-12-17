import time
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.config.settings import get_settings
from app.core.redis_client import get_redis_client


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.url.path in {"/health", "/ready", "/docs", "/openapi.json"}:
            return await call_next(request)

        settings = get_settings()
        if settings.APP_ENV == "test":
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        bucket = int(time.time() // 60)
        key = f"ratelimit:{client_ip}:{bucket}"

        try:
            redis_client = get_redis_client()
            current = redis_client.incr(key)
            if current == 1:
                redis_client.expire(key, 65)
            if current > settings.RATE_LIMIT_PER_MINUTE:
                return JSONResponse(
                    status_code=429,
                    content={
                        "error": {
                            "code": "rate_limit_exceeded",
                            "message": "Too many requests. Please retry shortly.",
                        }
                    },
                )
        except Exception:
            # Fail open if rate-limit store has transient error
            pass

        response = await call_next(request)
        return response
