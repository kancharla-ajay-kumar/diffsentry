import re
import secrets
from typing import Optional
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.core.security import (
    create_access_token,
    create_refresh_token,
    encrypt_secret,
    hash_password,
    verify_password,
)
from app.models.auth import Organization, OrganizationMember, Team, User
from app.models.governance import QualityGatePolicy
from app.schemas.auth import (
    AuthTokenResponse,
    OrganizationResponse,
    RegisterRequest,
    UserResponse,
)
from app.services.audit_service import record_audit_log


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or f"org-{secrets.token_hex(3)}"


def unique_org_slug(db: Session, base_name: str) -> str:
    base = slugify(base_name)
    candidate = base
    idx = 1
    while db.query(Organization).filter(Organization.slug == candidate).first():
        candidate = f"{base}-{idx}"
        idx += 1
    return candidate


def get_user_organizations(db: Session, user_id: str) -> list[OrganizationResponse]:
    rows = (
        db.query(Organization, OrganizationMember.role)
        .join(OrganizationMember, Organization.id == OrganizationMember.organization_id)
        .filter(OrganizationMember.user_id == user_id)
        .order_by(Organization.created_at.asc())
        .all()
    )
    return [
        OrganizationResponse(
            id=org.id,
            name=org.name,
            slug=org.slug,
            plan=org.plan,
            role=role,
            settings_json=org.settings_json or {},
            created_at=org.created_at,
        )
        for org, role in rows
    ]


def build_auth_response(db: Session, user: User) -> AuthTokenResponse:
    orgs = get_user_organizations(db, user.id)
    primary_org_id = orgs[0].id if orgs else None
    access = create_access_token(user.id, extra={"org_id": primary_org_id})
    refresh = create_refresh_token(user.id)
    return AuthTokenResponse(
        access_token=access,
        refresh_token=refresh,
        user=UserResponse.model_validate(user),
        organizations=orgs,
    )


def create_default_org_for_user(db: Session, user: User, org_name: Optional[str] = None) -> Organization:
    name = org_name or f"{user.full_name.split()[0]}'s Workspace"
    org = Organization(
        name=name,
        slug=unique_org_slug(db, name),
        plan="free",
        created_by_id=user.id,
        settings_json={"theme": "dark", "auto_review_prs": True},
    )
    db.add(org)
    db.flush()

    membership = OrganizationMember(
        organization_id=org.id,
        user_id=user.id,
        role="owner",
    )
    db.add(membership)

    default_team = Team(
        organization_id=org.id,
        name="Core Engineering",
        slug="core-engineering",
        description="Default engineering team",
        member_ids_json=[user.id],
    )
    db.add(default_team)

    default_policy = QualityGatePolicy(
        organization_id=org.id,
        name="Default Security & Review Gate",
        is_enabled=True,
        block_on_critical=True,
        block_on_high_security=True,
        max_risk_score=80.0,
        require_tests_for_high_risk=False,
        require_review_approval=False,
        rerun_on_push=True,
    )
    db.add(default_policy)
    db.flush()
    return org


def register_user(db: Session, payload: RegisterRequest, ip_address: Optional[str] = None) -> AuthTokenResponse:
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise AppException(status_code=409, detail="An account with this email already exists.", code="email_exists")

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        is_active=True,
        is_verified=True,
        preferences_json={"theme": "dark", "email_notifications": True},
    )
    db.add(user)
    db.flush()

    org = create_default_org_for_user(db, user, payload.organization_name)
    record_audit_log(
        db,
        action="auth.register",
        resource_type="user",
        resource_id=user.id,
        organization_id=org.id,
        actor_user_id=user.id,
        ip_address=ip_address,
        metadata={"email": user.email},
    )
    db.commit()
    db.refresh(user)
    return build_auth_response(db, user)


def authenticate_user(db: Session, email: str, password: str, ip_address: Optional[str] = None) -> AuthTokenResponse:
    user = db.query(User).filter(User.email == email.lower()).first()
    if not user or not verify_password(password, user.password_hash):
        raise AppException(status_code=401, detail="Invalid email or password.", code="invalid_credentials")
    if not user.is_active:
        raise AppException(status_code=403, detail="Account is disabled.", code="account_disabled")

    orgs = get_user_organizations(db, user.id)
    record_audit_log(
        db,
        action="auth.login",
        resource_type="user",
        resource_id=user.id,
        organization_id=orgs[0].id if orgs else None,
        actor_user_id=user.id,
        ip_address=ip_address,
    )
    db.commit()
    return build_auth_response(db, user)


def upsert_github_oauth_user(
    db: Session,
    *,
    github_id: str,
    github_username: str,
    email: str,
    full_name: str,
    avatar_url: Optional[str],
    access_token: str,
    ip_address: Optional[str] = None,
) -> User:
    encrypted_token = encrypt_secret(access_token)
    user = db.query(User).filter(User.github_id == str(github_id)).first()
    if not user:
        user = db.query(User).filter(User.email == email.lower()).first()

    if user:
        user.github_id = str(github_id)
        user.github_username = github_username
        user.avatar_url = avatar_url or user.avatar_url
        user.encrypted_github_token = encrypted_token
        user.is_verified = True
        db.flush()
    else:
        user = User(
            email=email.lower(),
            full_name=full_name or github_username,
            github_id=str(github_id),
            github_username=github_username,
            avatar_url=avatar_url,
            encrypted_github_token=encrypted_token,
            is_active=True,
            is_verified=True,
            preferences_json={"theme": "dark", "email_notifications": True},
        )
        db.add(user)
        db.flush()
        create_default_org_for_user(db, user, f"{github_username}'s Workspace")

    orgs = get_user_organizations(db, user.id)
    if not orgs:
        create_default_org_for_user(db, user)
        orgs = get_user_organizations(db, user.id)

    record_audit_log(
        db,
        action="auth.github_oauth",
        resource_type="user",
        resource_id=user.id,
        organization_id=orgs[0].id if orgs else None,
        actor_user_id=user.id,
        ip_address=ip_address,
        metadata={"github_username": github_username},
    )
    db.commit()
    db.refresh(user)
    return user
