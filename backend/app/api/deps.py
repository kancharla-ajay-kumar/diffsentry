from dataclasses import dataclass
from typing import Optional

from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import AppException
from app.core.security import decode_token
from app.models.auth import Organization, OrganizationMember, User

bearer_scheme = HTTPBearer(auto_error=False)

ROLE_HIERARCHY = {
    "viewer": 1,
    "developer": 2,
    "admin": 3,
    "owner": 4,
}


@dataclass
class OrgContext:
    user: User
    organization: Organization
    role: str


def _extract_token(request: Request, credentials: Optional[HTTPAuthorizationCredentials]) -> Optional[str]:
    if credentials and credentials.credentials:
        return credentials.credentials
    cookie_token = request.cookies.get("diffsentry_access_token")
    if cookie_token:
        return cookie_token
    return None


def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    token = _extract_token(request, credentials)
    if not token:
        raise AppException(status_code=401, detail="Authentication required.", code="unauthorized")
    try:
        payload = decode_token(token)
    except Exception:
        raise AppException(status_code=401, detail="Invalid or expired session token.", code="invalid_token")

    if payload.get("type") != "access":
        raise AppException(status_code=401, detail="Invalid token type.", code="invalid_token")

    user_id = payload.get("sub")
    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise AppException(status_code=401, detail="User not found or inactive.", code="unauthorized")
    return user


def get_org_context(
    request: Request,
    x_organization_id: Optional[str] = Header(default=None, alias="X-Organization-ID"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrgContext:
    org_id = x_organization_id or request.query_params.get("organization_id")

    query = (
        db.query(Organization, OrganizationMember.role)
        .join(OrganizationMember, Organization.id == OrganizationMember.organization_id)
        .filter(OrganizationMember.user_id == user.id)
    )
    if org_id:
        row = query.filter(Organization.id == org_id).first()
        if not row:
            raise AppException(
                status_code=403,
                detail="Access denied for the requested organization.",
                code="org_access_denied",
            )
    else:
        row = query.order_by(Organization.created_at.asc()).first()
        if not row:
            raise AppException(
                status_code=403,
                detail="User does not belong to any organization.",
                code="no_organization",
            )

    org, role = row
    return OrgContext(user=user, organization=org, role=role)


def require_role(min_role: str):
    min_level = ROLE_HIERARCHY[min_role]

    def _checker(ctx: OrgContext = Depends(get_org_context)) -> OrgContext:
        current_level = ROLE_HIERARCHY.get(ctx.role, 0)
        if current_level < min_level:
            raise AppException(
                status_code=403,
                detail=f"Requires '{min_role}' role or higher.",
                code="insufficient_permissions",
            )
        return ctx

    return _checker
