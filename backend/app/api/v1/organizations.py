from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, get_current_user, get_org_context, require_role
from app.core.database import get_db
from app.core.exceptions import AppException
from app.models.auth import Organization, OrganizationMember, Team, User
from app.schemas.auth import (
    MemberInviteRequest,
    MemberResponse,
    MemberRoleUpdateRequest,
    OrganizationCreateRequest,
    OrganizationResponse,
    OrganizationUpdateRequest,
    TeamCreateRequest,
    TeamResponse,
)
from app.services.audit_service import record_audit_log
from app.services.auth_service import get_user_organizations, slugify, unique_org_slug

router = APIRouter(prefix="/organizations", tags=["Organizations & RBAC"])


@router.get("", response_model=list[OrganizationResponse])
def list_my_organizations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return get_user_organizations(db, user.id)


@router.post("", response_model=OrganizationResponse, status_code=201)
def create_organization(
    payload: OrganizationCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    slug = slugify(payload.slug) if payload.slug else unique_org_slug(db, payload.name)
    if db.query(Organization).filter(Organization.slug == slug).first():
        raise AppException(status_code=409, detail="Organization slug is already taken.", code="slug_exists")

    org = Organization(
        name=payload.name.strip(),
        slug=slug,
        plan="free",
        created_by_id=user.id,
        settings_json={"theme": "dark", "auto_review_prs": True},
    )
    db.add(org)
    db.flush()

    membership = OrganizationMember(organization_id=org.id, user_id=user.id, role="owner")
    db.add(membership)
    record_audit_log(
        db,
        action="organization.created",
        resource_type="organization",
        resource_id=org.id,
        organization_id=org.id,
        actor_user_id=user.id,
    )
    db.commit()
    db.refresh(org)
    return OrganizationResponse(
        id=org.id,
        name=org.name,
        slug=org.slug,
        plan=org.plan,
        role="owner",
        settings_json=org.settings_json or {},
        created_at=org.created_at,
    )


@router.get("/current", response_model=OrganizationResponse)
def get_current_organization(ctx: OrgContext = Depends(get_org_context)):
    org = ctx.organization
    return OrganizationResponse(
        id=org.id,
        name=org.name,
        slug=org.slug,
        plan=org.plan,
        role=ctx.role,
        settings_json=org.settings_json or {},
        created_at=org.created_at,
    )


@router.patch("/current", response_model=OrganizationResponse)
def update_current_organization(
    payload: OrganizationUpdateRequest,
    ctx: OrgContext = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    org = db.query(Organization).filter(Organization.id == ctx.organization.id).first()
    if payload.name is not None:
        org.name = payload.name.strip()
    if payload.settings_json is not None:
        merged = dict(org.settings_json or {})
        merged.update(payload.settings_json)
        org.settings_json = merged
    record_audit_log(
        db,
        action="organization.updated",
        resource_type="organization",
        resource_id=org.id,
        organization_id=org.id,
        actor_user_id=ctx.user.id,
    )
    db.commit()
    db.refresh(org)
    return OrganizationResponse(
        id=org.id,
        name=org.name,
        slug=org.slug,
        plan=org.plan,
        role=ctx.role,
        settings_json=org.settings_json or {},
        created_at=org.created_at,
    )


@router.get("/members", response_model=list[MemberResponse])
def list_members(ctx: OrgContext = Depends(get_org_context), db: Session = Depends(get_db)):
    rows = (
        db.query(OrganizationMember, User)
        .join(User, OrganizationMember.user_id == User.id)
        .filter(OrganizationMember.organization_id == ctx.organization.id)
        .order_by(OrganizationMember.created_at.asc())
        .all()
    )
    return [
        MemberResponse(
            id=m.id,
            user_id=u.id,
            email=u.email,
            full_name=u.full_name,
            avatar_url=u.avatar_url,
            role=m.role,
            created_at=m.created_at,
        )
        for m, u in rows
    ]


@router.post("/members", response_model=MemberResponse, status_code=201)
def add_member(
    payload: MemberInviteRequest,
    ctx: OrgContext = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    if payload.role == "owner" and ctx.role != "owner":
        raise AppException(status_code=403, detail="Only owners can assign the owner role.", code="owner_required")

    target = db.query(User).filter(User.email == payload.email.lower()).first()
    if not target:
        raise AppException(status_code=404, detail="No DiffSentry user found with this email.", code="user_not_found")

    existing = (
        db.query(OrganizationMember)
        .filter(
            OrganizationMember.organization_id == ctx.organization.id,
            OrganizationMember.user_id == target.id,
        )
        .first()
    )
    if existing:
        raise AppException(status_code=409, detail="User is already a member of this organization.", code="already_member")

    member = OrganizationMember(
        organization_id=ctx.organization.id,
        user_id=target.id,
        role=payload.role,
    )
    db.add(member)
    record_audit_log(
        db,
        action="organization.member_added",
        resource_type="organization_member",
        resource_id=target.id,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        metadata={"role": payload.role, "email": target.email},
    )
    db.commit()
    db.refresh(member)
    return MemberResponse(
        id=member.id,
        user_id=target.id,
        email=target.email,
        full_name=target.full_name,
        avatar_url=target.avatar_url,
        role=member.role,
        created_at=member.created_at,
    )


@router.patch("/members/{member_id}", response_model=MemberResponse)
def update_member_role(
    member_id: str,
    payload: MemberRoleUpdateRequest,
    ctx: OrgContext = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    member = (
        db.query(OrganizationMember)
        .filter(
            OrganizationMember.id == member_id,
            OrganizationMember.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not member:
        raise AppException(status_code=404, detail="Member not found.", code="member_not_found")
    if (member.role == "owner" or payload.role == "owner") and ctx.role != "owner":
        raise AppException(status_code=403, detail="Only owners can modify owner roles.", code="owner_required")

    member.role = payload.role
    user = db.query(User).filter(User.id == member.user_id).first()
    record_audit_log(
        db,
        action="organization.member_role_updated",
        resource_type="organization_member",
        resource_id=member.id,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        metadata={"new_role": payload.role},
    )
    db.commit()
    return MemberResponse(
        id=member.id,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        avatar_url=user.avatar_url,
        role=member.role,
        created_at=member.created_at,
    )


@router.delete("/members/{member_id}")
def remove_member(
    member_id: str,
    ctx: OrgContext = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    member = (
        db.query(OrganizationMember)
        .filter(
            OrganizationMember.id == member_id,
            OrganizationMember.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not member:
        raise AppException(status_code=404, detail="Member not found.", code="member_not_found")
    if member.role == "owner":
        owners_count = (
            db.query(OrganizationMember)
            .filter(
                OrganizationMember.organization_id == ctx.organization.id,
                OrganizationMember.role == "owner",
            )
            .count()
        )
        if owners_count <= 1:
            raise AppException(status_code=400, detail="Cannot remove the last organization owner.", code="last_owner")

    db.delete(member)
    record_audit_log(
        db,
        action="organization.member_removed",
        resource_type="organization_member",
        resource_id=member_id,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
    )
    db.commit()
    return {"status": "removed"}


@router.get("/teams", response_model=list[TeamResponse])
def list_teams(ctx: OrgContext = Depends(get_org_context), db: Session = Depends(get_db)):
    teams = (
        db.query(Team)
        .filter(Team.organization_id == ctx.organization.id)
        .order_by(Team.created_at.asc())
        .all()
    )
    return [TeamResponse.model_validate(t) for t in teams]


@router.post("/teams", response_model=TeamResponse, status_code=201)
def create_team(
    payload: TeamCreateRequest,
    ctx: OrgContext = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    slug = slugify(payload.name)
    if (
        db.query(Team)
        .filter(Team.organization_id == ctx.organization.id, Team.slug == slug)
        .first()
    ):
        raise AppException(status_code=409, detail="Team with this name already exists.", code="team_exists")
    team = Team(
        organization_id=ctx.organization.id,
        name=payload.name.strip(),
        slug=slug,
        description=payload.description,
        member_ids_json=payload.member_ids,
    )
    db.add(team)
    record_audit_log(
        db,
        action="team.created",
        resource_type="team",
        resource_id=team.id,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
    )
    db.commit()
    db.refresh(team)
    return TeamResponse.model_validate(team)
