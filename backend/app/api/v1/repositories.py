from typing import Optional
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, get_org_context, require_role
from app.core.database import get_db
from app.core.exceptions import AppException
from app.core.security import decrypt_secret, encrypt_secret
from app.embeddings.indexer import index_repository_files, semantic_search_code
from app.integrations.github_client import GitHubClient
from app.models.github import PullRequest, Repository, RepositoryConnection
from app.models.intelligence import (
    DependencyRecord,
    FileMetric,
    RepositoryMetric,
    SBOMRecord,
    SecurityFinding,
)
from app.services.audit_service import record_audit_log
from app.services.github_service import import_github_repository, sync_repository_data
from app.services.prediction_service import build_change_impact_graph

router = APIRouter(prefix="/repositories", tags=["Repositories & Code Intelligence"])


class GitHubConnectTokenRequest(BaseModel):
    account_login: str = Field(min_length=1, max_length=255)
    access_token: str = Field(min_length=4)


class RepoImportRequest(BaseModel):
    full_name: str = Field(min_length=3, max_length=512, description="owner/repo")
    connection_id: Optional[str] = None
    sync_immediately: bool = True


class ManualIndexRequest(BaseModel):
    files: dict[str, str]


@router.post("/connections", status_code=201)
def create_github_connection(
    payload: GitHubConnectTokenRequest,
    ctx: OrgContext = Depends(require_role("developer")),
    db: Session = Depends(get_db),
):
    conn = RepositoryConnection(
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        provider="github",
        account_login=payload.account_login.strip(),
        encrypted_access_token=encrypt_secret(payload.access_token.strip()),
        is_active=True,
    )
    db.add(conn)
    record_audit_log(
        db,
        action="github.connection_created",
        resource_type="repository_connection",
        resource_id=conn.id,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        metadata={"account_login": conn.account_login},
    )
    db.commit()
    db.refresh(conn)
    return {
        "id": conn.id,
        "provider": conn.provider,
        "account_login": conn.account_login,
        "is_active": conn.is_active,
        "created_at": conn.created_at,
    }


@router.get("/connections")
def list_connections(ctx: OrgContext = Depends(get_org_context), db: Session = Depends(get_db)):
    conns = (
        db.query(RepositoryConnection)
        .filter(
            RepositoryConnection.organization_id == ctx.organization.id,
            RepositoryConnection.is_active.is_(True),
        )
        .all()
    )
    return [
        {
            "id": c.id,
            "provider": c.provider,
            "account_login": c.account_login,
            "scopes": c.scopes,
            "is_active": c.is_active,
            "created_at": c.created_at,
        }
        for c in conns
    ]


@router.get("/github/remote")
def list_remote_github_repos(
    connection_id: Optional[str] = Query(default=None),
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
):
    token = None
    if connection_id:
        conn = (
            db.query(RepositoryConnection)
            .filter(
                RepositoryConnection.id == connection_id,
                RepositoryConnection.organization_id == ctx.organization.id,
                RepositoryConnection.is_active.is_(True),
            )
            .first()
        )
        if conn:
            token = decrypt_secret(conn.encrypted_access_token)
    elif ctx.user.encrypted_github_token:
        token = decrypt_secret(ctx.user.encrypted_github_token)

    if not token:
        return {"connected": False, "repositories": [], "message": "Connect GitHub OAuth or a repository connection first."}

    try:
        repos = GitHubClient(token).list_user_repos(per_page=50)
        return {
            "connected": True,
            "repositories": [
                {
                    "id": r["id"],
                    "full_name": r["full_name"],
                    "name": r["name"],
                    "private": r["private"],
                    "language": r.get("language"),
                    "default_branch": r.get("default_branch", "main"),
                    "description": r.get("description"),
                    "html_url": r.get("html_url"),
                }
                for r in repos
            ],
        }
    except Exception as exc:
        raise AppException(status_code=400, detail=f"GitHub API error: {exc}", code="github_api_error")


@router.get("")
def list_repositories(
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
):
    q = db.query(Repository).filter(
        Repository.organization_id == ctx.organization.id,
        Repository.is_active.is_(True),
    )
    if search:
        q = q.filter(Repository.full_name.ilike(f"%{search}%"))
    total = q.count()
    items = q.order_by(Repository.updated_at.desc()).offset((page - 1) * page_size).limit(page_size).all()

    enriched = []
    for r in items:
        metric = db.query(RepositoryMetric).filter(RepositoryMetric.repository_id == r.id).first()
        pr_count = db.query(PullRequest).filter(PullRequest.repository_id == r.id).count()
        sec_count = db.query(SecurityFinding).filter(
            SecurityFinding.repository_id == r.id, SecurityFinding.status == "open"
        ).count()
        enriched.append(
            {
                "id": r.id,
                "name": r.name,
                "full_name": r.full_name,
                "owner_login": r.owner_login,
                "default_branch": r.default_branch,
                "language": r.language,
                "is_private": r.is_private,
                "description": r.description,
                "html_url": r.html_url,
                "branches": r.branches_json or [],
                "last_synced_at": r.last_synced_at,
                "last_indexed_at": r.last_indexed_at,
                "health_score": metric.health_score if metric else 100.0,
                "security_score": metric.security_score if metric else 100.0,
                "pull_requests_count": pr_count,
                "open_vulnerabilities_count": sec_count,
            }
        )
    return {"items": enriched, "total": total, "page": page, "page_size": page_size}


@router.post("/import", status_code=201)
def import_repository(
    payload: RepoImportRequest,
    ctx: OrgContext = Depends(require_role("developer")),
    db: Session = Depends(get_db),
):
    token = None
    if payload.connection_id:
        conn = (
            db.query(RepositoryConnection)
            .filter(
                RepositoryConnection.id == payload.connection_id,
                RepositoryConnection.organization_id == ctx.organization.id,
            )
            .first()
        )
        if not conn:
            raise AppException(status_code=404, detail="Connection not found.", code="connection_not_found")
        token = decrypt_secret(conn.encrypted_access_token)
    elif ctx.user.encrypted_github_token:
        token = decrypt_secret(ctx.user.encrypted_github_token)

    repo = import_github_repository(
        db,
        organization_id=ctx.organization.id,
        full_name=payload.full_name.strip(),
        connection_id=payload.connection_id,
        token=token,
    )
    sync_summary = None
    if payload.sync_immediately:
        try:
            sync_summary = sync_repository_data(db, repo, token=token)
        except Exception as exc:
            sync_summary = {"warning": f"Imported repository, partial sync error: {exc}"}

    record_audit_log(
        db,
        action="repository.imported",
        resource_type="repository",
        resource_id=repo.id,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        metadata={"full_name": repo.full_name},
    )
    db.commit()
    return {"repository_id": repo.id, "full_name": repo.full_name, "sync": sync_summary}


@router.get("/{repo_id}")
def get_repository_details(
    repo_id: str,
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
):
    repo = (
        db.query(Repository)
        .filter(Repository.id == repo_id, Repository.organization_id == ctx.organization.id)
        .first()
    )
    if not repo:
        raise AppException(status_code=404, detail="Repository not found.", code="repo_not_found")

    metric = db.query(RepositoryMetric).filter(RepositoryMetric.repository_id == repo.id).first()
    file_metrics = (
        db.query(FileMetric)
        .filter(FileMetric.repository_id == repo.id)
        .order_by(FileMetric.complexity_score.desc())
        .limit(50)
        .all()
    )
    pull_requests = (
        db.query(PullRequest)
        .filter(PullRequest.repository_id == repo.id)
        .order_by(PullRequest.created_at.desc())
        .limit(20)
        .all()
    )
    return {
        "repository": {
            "id": repo.id,
            "name": repo.name,
            "full_name": repo.full_name,
            "default_branch": repo.default_branch,
            "language": repo.language,
            "is_private": repo.is_private,
            "description": repo.description,
            "html_url": repo.html_url,
            "branches": repo.branches_json or [],
            "last_synced_at": repo.last_synced_at,
            "last_indexed_at": repo.last_indexed_at,
        },
        "metrics": {
            "health_score": metric.health_score if metric else 100.0,
            "security_score": metric.security_score if metric else 100.0,
            "maintainability_score": metric.maintainability_score if metric else 100.0,
            "total_files": metric.total_files if metric else len(file_metrics),
            "total_loc": metric.total_loc if metric else sum(f.loc for f in file_metrics),
            "architecture_summary": metric.architecture_summary if metric else "Run repository sync/indexing to generate architecture summary.",
        },
        "file_metrics": [
            {
                "id": fm.id,
                "file_path": fm.file_path,
                "language": fm.language,
                "loc": fm.loc,
                "complexity_score": fm.complexity_score,
                "symbols": fm.symbols_json or [],
                "dependencies": fm.dependencies_json or [],
            }
            for fm in file_metrics
        ],
        "pull_requests": [
            {
                "id": pr.id,
                "number": pr.number,
                "title": pr.title,
                "state": pr.state,
                "author_login": pr.author_login,
                "risk_score": pr.risk_score,
                "created_at": pr.created_at,
            }
            for pr in pull_requests
        ],
    }


@router.post("/{repo_id}/sync")
def sync_repository(
    repo_id: str,
    ctx: OrgContext = Depends(require_role("developer")),
    db: Session = Depends(get_db),
):
    repo = (
        db.query(Repository)
        .filter(Repository.id == repo_id, Repository.organization_id == ctx.organization.id)
        .first()
    )
    if not repo:
        raise AppException(status_code=404, detail="Repository not found.", code="repo_not_found")
    token = decrypt_secret(ctx.user.encrypted_github_token or "") if ctx.user.encrypted_github_token else None
    result = sync_repository_data(db, repo, token=token)
    record_audit_log(
        db,
        action="repository.synced",
        resource_type="repository",
        resource_id=repo.id,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
    )
    db.commit()
    return result


@router.post("/{repo_id}/index")
def index_repository_manual(
    repo_id: str,
    payload: ManualIndexRequest,
    ctx: OrgContext = Depends(require_role("developer")),
    db: Session = Depends(get_db),
):
    repo = (
        db.query(Repository)
        .filter(Repository.id == repo_id, Repository.organization_id == ctx.organization.id)
        .first()
    )
    if not repo:
        raise AppException(status_code=404, detail="Repository not found.", code="repo_not_found")
    stats = index_repository_files(
        db, organization_id=ctx.organization.id, repository_id=repo.id, files=payload.files
    )
    return stats


@router.get("/{repo_id}/search")
def semantic_search(
    repo_id: str,
    q: str = Query(..., min_length=2),
    limit: int = Query(default=10, ge=1, le=30),
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
):
    repo = (
        db.query(Repository)
        .filter(Repository.id == repo_id, Repository.organization_id == ctx.organization.id)
        .first()
    )
    if not repo:
        raise AppException(status_code=404, detail="Repository not found.", code="repo_not_found")
    matches = semantic_search_code(
        db,
        organization_id=ctx.organization.id,
        repository_id=repo.id,
        query=q,
        limit=limit,
    )
    return {"query": q, "results": matches}


@router.get("/{repo_id}/impact")
def get_change_impact(
    repo_id: str,
    files: Optional[str] = Query(default=None, description="Comma-separated target files"),
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
):
    repo = (
        db.query(Repository)
        .filter(Repository.id == repo_id, Repository.organization_id == ctx.organization.id)
        .first()
    )
    if not repo:
        raise AppException(status_code=404, detail="Repository not found.", code="repo_not_found")
    target_list = [f.strip() for f in files.split(",") if f.strip()] if files else []
    return build_change_impact_graph(
        db, organization_id=ctx.organization.id, repository_id=repo.id, target_files=target_list
    )


@router.get("/{repo_id}/dependencies")
def get_dependencies_and_sbom(
    repo_id: str,
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
):
    repo = (
        db.query(Repository)
        .filter(Repository.id == repo_id, Repository.organization_id == ctx.organization.id)
        .first()
    )
    if not repo:
        raise AppException(status_code=404, detail="Repository not found.", code="repo_not_found")
    deps = db.query(DependencyRecord).filter(DependencyRecord.repository_id == repo.id).all()
    sbom = (
        db.query(SBOMRecord)
        .filter(SBOMRecord.repository_id == repo.id)
        .order_by(SBOMRecord.created_at.desc())
        .first()
    )
    return {
        "dependencies": [
            {
                "id": d.id,
                "ecosystem": d.ecosystem,
                "package_name": d.package_name,
                "current_version": d.current_version,
                "latest_version": d.latest_version,
                "license_name": d.license_name,
                "risk_level": d.risk_level,
                "manifest_path": d.manifest_path,
                "vulnerabilities": d.vulnerabilities_json or [],
            }
            for d in deps
        ],
        "sbom": sbom.document_json if sbom else None,
    }


@router.delete("/{repo_id}")
def disconnect_repository(
    repo_id: str,
    ctx: OrgContext = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    repo = (
        db.query(Repository)
        .filter(Repository.id == repo_id, Repository.organization_id == ctx.organization.id)
        .first()
    )
    if not repo:
        raise AppException(status_code=404, detail="Repository not found.", code="repo_not_found")
    repo.is_active = False
    record_audit_log(
        db,
        action="repository.disconnected",
        resource_type="repository",
        resource_id=repo.id,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        metadata={"full_name": repo.full_name},
    )
    db.commit()
    return {"status": "disconnected", "repository_id": repo.id}
