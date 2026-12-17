from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.config.settings import get_settings
from app.core.database import Base, check_db_health, engine
from app.core.exceptions import AppException, app_exception_handler, unhandled_exception_handler
from app.core.logging import configure_logging
from app.core.redis_client import check_redis_health
from app.middleware.rate_limit import RateLimitMiddleware

settings = get_settings()
configure_logging(debug=settings.DEBUG)


def create_app() -> FastAPI:
    app = FastAPI(
        title="DiffSentry API",
        version="1.0.0",
        description="AI-Powered Code Intelligence, Security & Bug Prediction Platform",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RateLimitMiddleware)

    app.add_exception_handler(AppException, app_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)

    @app.get("/health", tags=["Health"])
    def health_check():
        return {"status": "ok", "service": "diffsentry-api", "version": "1.0.0"}

    @app.get("/ready", tags=["Health"])
    def readiness_check():
        db_ok = check_db_health()
        redis_ok, redis_mode = check_redis_health()
        return {
            "status": "ready" if db_ok else "degraded",
            "database": "connected" if db_ok else "error",
            "redis": redis_mode if redis_ok else "fallback",
        }

    app.include_router(api_router)
    return app


app = create_app()

# Ensure local SQLite dev tables exist if running without Alembic in dev mode
if settings.APP_ENV != "production" and settings.DATABASE_URL.startswith("sqlite"):
    from app import models as _models  # noqa: F401
    Base.metadata.create_all(bind=engine)
