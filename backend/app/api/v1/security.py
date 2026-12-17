from typing import Optional
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, get_org_context, require_role
from app.core.database import get_db
from app.core.exceptions import AppException
from app.models.github import Repository
from app.models.intelligence import BugPrediction, RepositoryMetric, SecurityFinding
from app.security.scanner import scan_files_security
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/security", tags=["Security & Predictions"])


class AdhocSecurityScanRequest(BaseModel):
    repository_id: str
    files: dict[str, str]


class VulnerabilityStatusRequest(BaseModel):
    status: str = Field(pattern="^(open|resolved|ignored|false_positive)$")


@router.get("/vulnerabilities")
def list_vulnerabilities(
    repository_id: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
):
    q = db.query(SecurityFinding, Repository.full_name).join(
        Repository, SecurityFinding.repository_id == Repository.id
    ).filter(SecurityFinding.organization_id == ctx.organization.id)

    if repository_id:
        q = q.filter(SecurityFinding.repository_id == repository_id)
    if severity:
        q = q.filter(SecurityFinding.severity == severity)
    if status:
        q = q.filter(SecurityFinding.status == status)

    rows = q.order_by(SecurityFinding.risk_score.desc(), SecurityFinding.created_at.desc()).limit(100).all()
    items = [
        {
            "id": sf.id,
            "repository_id": sf.repository_id,
            "repository_full_name": repo_name,
            "scanner": sf.scanner,
            "rule_id": sf.rule_id,
            "category": sf.category,
            "owasp_category": sf.owasp_category,
            "cve_id": sf.cve_id,
            "severity": sf.severity,
            "risk_score": sf.risk_score,
            "file_path": sf.file_path,
            "line_number": sf.line_number,
            "evidence": sf.evidence,
            "remediation": sf.remediation,
            "status": sf.status,
            "created_at": sf.created_at,
        }
        for sf, repo_name in rows
    ]
    summary = {
        "total": len(items),
        "critical": sum(1 for i in items if i["severity"] == "critical"),
        "high": sum(1 for i in items if i["severity"] == "high"),
        "medium": sum(1 for i in items if i["severity"] == "medium"),
        "low": sum(1 for i in items if i["severity"] == "low"),
        "average_risk_score": round(sum(i["risk_score"] for i in items) / max(1, len(items)), 1) if items else 0.0,
    }
    return {"items": items, "summary": summary}


@router.get("/vulnerabilities/{vuln_id}")
def get_vulnerability_details(
    vuln_id: str,
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
):
    row = (
        db.query(SecurityFinding, Repository.full_name)
        .join(Repository, SecurityFinding.repository_id == Repository.id)
        .filter(
            SecurityFinding.id == vuln_id,
            SecurityFinding.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not row:
        raise AppException(status_code=404, detail="Vulnerability not found.", code="vuln_not_found")
    sf, repo_name = row
    return {
        "id": sf.id,
        "repository_id": sf.repository_id,
        "repository_full_name": repo_name,
        "pull_request_id": sf.pull_request_id,
        "scanner": sf.scanner,
        "rule_id": sf.rule_id,
        "category": sf.category,
        "owasp_category": sf.owasp_category,
        "cve_id": sf.cve_id,
        "severity": sf.severity,
        "risk_score": sf.risk_score,
        "file_path": sf.file_path,
        "line_number": sf.line_number,
        "evidence": sf.evidence,
        "remediation": sf.remediation,
        "status": sf.status,
        "created_at": sf.created_at,
    }


@router.patch("/vulnerabilities/{vuln_id}")
def update_vulnerability_status(
    vuln_id: str,
    payload: VulnerabilityStatusRequest,
    ctx: OrgContext = Depends(require_role("developer")),
    db: Session = Depends(get_db),
):
    sf = (
        db.query(SecurityFinding)
        .filter(
            SecurityFinding.id == vuln_id,
            SecurityFinding.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not sf:
        raise AppException(status_code=404, detail="Vulnerability not found.", code="vuln_not_found")
    sf.status = payload.status
    record_audit_log(
        db,
        action="security.vulnerability_status_updated",
        resource_type="security_finding",
        resource_id=sf.id,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        metadata={"status": payload.status},
    )
    db.commit()
    return {"id": sf.id, "status": sf.status}


@router.post("/scan", status_code=201)
def run_security_scan(
    payload: AdhocSecurityScanRequest,
    ctx: OrgContext = Depends(require_role("developer")),
    db: Session = Depends(get_db),
):
    repo = (
        db.query(Repository)
        .filter(
            Repository.id == payload.repository_id,
            Repository.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not repo:
        raise AppException(status_code=404, detail="Repository not found.", code="repo_not_found")

    detected = scan_files_security(payload.files)
    saved = []
    for item in detected:
        sf = SecurityFinding(
            organization_id=ctx.organization.id,
            repository_id=repo.id,
            scanner=item.scanner,
            rule_id=item.rule_id,
            category=item.category,
            owasp_category=item.owasp_category,
            cve_id=item.cve_id,
            severity=item.severity,
            risk_score=item.risk_score,
            file_path=item.file_path,
            line_number=item.line_number,
            evidence=item.evidence,
            remediation=item.remediation,
        )
        db.add(sf)
        db.flush()
        saved.append(sf)

    # Update repository security score
    repo_metric = db.query(RepositoryMetric).filter(RepositoryMetric.repository_id == repo.id).first()
    penalty = min(85.0, sum(15.0 if s.severity == "critical" else (8.0 if s.severity == "high" else 3.0) for s in saved))
    sec_score = round(max(15.0, 100.0 - penalty), 2)
    if repo_metric:
        repo_metric.security_score = sec_score
        repo_metric.health_score = round((sec_score + repo_metric.maintainability_score) / 2.0, 2)
    else:
        db.add(
            RepositoryMetric(
                organization_id=ctx.organization.id,
                repository_id=repo.id,
                security_score=sec_score,
                health_score=sec_score,
            )
        )
    db.commit()
    return {"findings_count": len(saved), "security_score": sec_score}


@router.get("/predictions")
def list_bug_predictions(
    repository_id: Optional[str] = Query(default=None),
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
):
    q = db.query(BugPrediction, Repository.full_name).join(
        Repository, BugPrediction.repository_id == Repository.id
    ).filter(BugPrediction.organization_id == ctx.organization.id)
    if repository_id:
        q = q.filter(BugPrediction.repository_id == repository_id)

    rows = q.order_by(BugPrediction.pr_risk_score.desc(), BugPrediction.created_at.desc()).limit(50).all()
    return {
        "items": [
            {
                "id": bp.id,
                "repository_id": bp.repository_id,
                "repository_full_name": repo_name,
                "pull_request_id": bp.pull_request_id,
                "file_path": bp.file_path,
                "file_risk_score": bp.file_risk_score,
                "pr_risk_score": bp.pr_risk_score,
                "repo_risk_score": bp.repo_risk_score,
                "regression_likelihood": bp.regression_likelihood,
                "model_version": bp.model_version,
                "contributing_factors": bp.contributing_factors_json or [],
                "created_at": bp.created_at,
            }
            for bp, repo_name in rows
        ]
    }
