import secrets
from typing import Optional
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.config.settings import get_settings
from app.core.database import get_db
from app.core.exceptions import AppException
from app.core.redis_client import get_redis_client
from app.core.security import decode_token, hash_password, verify_password
from app.models.auth import User
from app.schemas.auth import (
    AuthTokenResponse,
    LoginRequest,
    OrganizationResponse,
    PasswordChangeRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    UserResponse,
)
from app.services.audit_service import record_audit_log
from app.services.auth_service import (
    authenticate_user,
    build_auth_response,
    get_user_organizations,
    register_user,
    upsert_github_oauth_user,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _set_auth_cookies(response: Response, auth: AuthTokenResponse) -> None:
    settings = get_settings()
    response.set_cookie(
        key="diffsentry_access_token",
        value=auth.access_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    response.set_cookie(
        key="diffsentry_refresh_token",
        value=auth.refresh_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/",
    )


@router.post("/register", response_model=AuthTokenResponse, status_code=201)
def register(payload: RegisterRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else None
    auth = register_user(db, payload, ip_address=ip)
    _set_auth_cookies(response, auth)
    return auth


@router.post("/login", response_model=AuthTokenResponse)
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else None
    auth = authenticate_user(db, payload.email, payload.password, ip_address=ip)
    _set_auth_cookies(response, auth)
    return auth


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie("diffsentry_access_token", path="/")
    response.delete_cookie("diffsentry_refresh_token", path="/")
    return {"status": "logged_out"}


@router.post("/refresh", response_model=AuthTokenResponse)
def refresh_session(request: Request, response: Response, db: Session = Depends(get_db)):
    token = request.cookies.get("diffsentry_refresh_token")
    if not token:
        raise AppException(status_code=401, detail="Refresh token missing.", code="missing_refresh")
    try:
        payload = decode_token(token)
    except Exception:
        raise AppException(status_code=401, detail="Invalid or expired refresh token.", code="invalid_refresh")
    if payload.get("type") != "refresh":
        raise AppException(status_code=401, detail="Invalid token type.", code="invalid_refresh")
    user = db.query(User).filter(User.id == payload.get("sub")).first()
    if not user or not user.is_active:
        raise AppException(status_code=401, detail="User inactive or not found.", code="unauthorized")
    auth = build_auth_response(db, user)
    _set_auth_cookies(response, auth)
    return auth


@router.get("/me")
def get_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    orgs: list[OrganizationResponse] = get_user_organizations(db, user.id)
    return {
        "user": UserResponse.model_validate(user),
        "organizations": orgs,
    }


@router.patch("/me", response_model=UserResponse)
def update_profile(
    payload: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.preferences_json is not None:
        merged = dict(user.preferences_json or {})
        merged.update(payload.preferences_json)
        user.preferences_json = merged
    record_audit_log(
        db,
        action="user.profile_updated",
        resource_type="user",
        resource_id=user.id,
        actor_user_id=user.id,
    )
    db.commit()
    db.refresh(user)
    return UserResponse.model_validate(user)


@router.post("/change-password")
def change_password(
    payload: PasswordChangeRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.password_hash and not verify_password(payload.current_password, user.password_hash):
        raise AppException(status_code=400, detail="Current password is incorrect.", code="invalid_password")
    user.password_hash = hash_password(payload.new_password)
    record_audit_log(
        db,
        action="user.password_changed",
        resource_type="user",
        resource_id=user.id,
        actor_user_id=user.id,
    )
    db.commit()
    return {"status": "password_updated"}


@router.get("/github/url")
def github_oauth_url(redirect_to: Optional[str] = Query(default=None)):
    settings = get_settings()
    if not settings.GITHUB_CLIENT_ID:
        return {
            "configured": False,
            "url": None,
            "message": "GitHub OAuth is not configured yet (GITHUB_CLIENT_ID missing).",
        }
    state = secrets.token_urlsafe(32)
    redis_client = get_redis_client()
    redis_client.setex(f"oauth_state:{state}", 600, redirect_to or "/dashboard")

    params = urlencode(
        {
            "client_id": settings.GITHUB_CLIENT_ID,
            "redirect_uri": settings.GITHUB_OAUTH_REDIRECT_URI,
            "scope": "read:user user:email repo",
            "state": state,
        }
    )
    return {
        "configured": True,
        "url": f"https://github.com/login/oauth/authorize?{params}",
        "state": state,
    }


@router.get("/github/callback")
async def github_oauth_callback(
    code: str = Query(...),
    state: str = Query(...),
    request: Request = None,
    db: Session = Depends(get_db),
):
    settings = get_settings()
    if not settings.GITHUB_CLIENT_ID or not settings.GITHUB_CLIENT_SECRET:
        raise AppException(status_code=503, detail="GitHub OAuth credentials are not configured.", code="oauth_unconfigured")

    redis_client = get_redis_client()
    state_key = f"oauth_state:{state}"
    redirect_to = redis_client.get(state_key)
    if not redirect_to:
        raise AppException(status_code=400, detail="Invalid or expired OAuth state parameter.", code="invalid_oauth_state")
    redis_client.delete(state_key)

    async with httpx.AsyncClient(timeout=15.0) as client:
        token_resp = await client.post(
            "https://github.com/login/oauth/access_token",
            headers={"Accept": "application/json"},
            data={
                "client_id": settings.GITHUB_CLIENT_ID,
                "client_secret": settings.GITHUB_CLIENT_SECRET,
                "code": code,
                "redirect_uri": settings.GITHUB_OAUTH_REDIRECT_URI,
            },
        )
        token_data = token_resp.json()
        access_token = token_data.get("access_token")
        if not access_token:
            raise AppException(status_code=400, detail="GitHub OAuth token exchange failed.", code="oauth_failed")

        gh_headers = {"Authorization": f"Bearer {access_token}", "Accept": "application/vnd.github+json"}
        user_resp = await client.get("https://api.github.com/user", headers=gh_headers)
        if user_resp.status_code != 200:
            raise AppException(status_code=400, detail="Failed to fetch GitHub user profile.", code="oauth_failed")
        gh_user = user_resp.json()

        email = gh_user.get("email")
        if not email:
            emails_resp = await client.get("https://api.github.com/user/emails", headers=gh_headers)
            if emails_resp.status_code == 200:
                for item in emails_resp.json():
                    if item.get("primary") and item.get("verified"):
                        email = item.get("email")
                        break
        if not email:
            email = f"{gh_user.get('login', 'github-user')}@users.noreply.github.com"

    ip = request.client.host if request and request.client else None
    user = upsert_github_oauth_user(
        db,
        github_id=str(gh_user["id"]),
        github_username=gh_user["login"],
        email=email,
        full_name=gh_user.get("name") or gh_user["login"],
        avatar_url=gh_user.get("avatar_url"),
        access_token=access_token,
        ip_address=ip,
    )
    auth = build_auth_response(db, user)
    target = f"{settings.FRONTEND_URL.rstrip('/')}/github/callback?token={auth.access_token}&next={redirect_to}"
    redirect = RedirectResponse(url=target, status_code=302)
    _set_auth_cookies(redirect, auth)
    return redirect
