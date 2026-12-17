from fastapi import APIRouter

from app.api.v1 import analytics, auth, organizations, pull_requests, repositories, security, tests, webhooks

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(organizations.router)
api_router.include_router(repositories.router)
api_router.include_router(pull_requests.router)
api_router.include_router(security.router)
api_router.include_router(tests.router)
api_router.include_router(analytics.router)
api_router.include_router(webhooks.router)
