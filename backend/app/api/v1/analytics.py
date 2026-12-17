from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai.llm_provider import LLMClient
from app.api.deps import OrgContext, get_org_context, require_role
from app.core.database import get_db
from app.core.exceptions import AppException
from app.models.github import PullRequest, Repository
from app.models.governance import (
    AIUsageMetric,
    AuditLog,
    ModelEvaluationRecord,
    Notification,
    QualityGatePolicy,
    ReviewFeedback,
)
from app.models.intelligence import RepositoryMetric, Review, ReviewFinding, SecurityFinding
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/analytics", tags=["Analytics, Quality Gates & Observability"])


class PolicyCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    repository_id: Optional[str] = None
    is_enabled: bool = True
    block_on_critical: bool = True
    block_on_high_security: bool = True
    max_risk_score: float = Field(default=80.0, ge=0.0, le=100.0)
    require_tests_for_high_risk: bool = False
    require_review_approval: bool = False
    rerun_on_push: bool = True


@router.get("/team")
def get_team_analytics(
    days: int = Query(default=30, ge=1, le=365),
    repository_id: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
):
    since = datetime.now(timezone.utc) - timedelta(days=days)
    org_id = ctx.organization.id

    repos_q = db.query(Repository).filter(Repository.organization_id == org_id, Repository.is_active.is_(True))
    prs_q = db.query(PullRequest).filter(PullRequest.organization_id == org_id, PullRequest.created_at >= since)
    reviews_q = db.query(Review).filter(Review.organization_id == org_id, Review.created_at >= since)
    findings_q = db.query(ReviewFinding).filter(ReviewFinding.organization_id == org_id, ReviewFinding.created_at >= since)
    sec_q = db.query(SecurityFinding).filter(SecurityFinding.organization_id == org_id, SecurityFinding.created_at >= since)

    if repository_id:
        prs_q = prs_q.filter(PullRequest.repository_id == repository_id)
        reviews_q = reviews_q.filter(Review.repository_id == repository_id)
        sec_q = sec_q.filter(SecurityFinding.repository_id == repository_id)
    if severity:
        findings_q = findings_q.filter(ReviewFinding.severity == severity)
        sec_q = sec_q.filter(SecurityFinding.severity == severity)

    reviews = reviews_q.all()
    findings = findings_q.all()
    sec_findings = sec_q.all()

    feedback_rows = db.query(ReviewFeedback).filter(ReviewFeedback.organization_id == org_id).all()
    total_fb = len(feedback_rows)
    accepted_fb = sum(1 for f in feedback_rows if f.verdict in ("accepted", "fixed"))
    fp_fb = sum(1 for f in feedback_rows if f.verdict == "false_positive")

    avg_duration = round(sum(r.duration_ms for r in reviews) / max(1, len(reviews)), 1) if reviews else 0.0
    repo_metrics = db.query(RepositoryMetric).filter(RepositoryMetric.organization_id == org_id).all()
    avg_health = round(sum(m.health_score for m in repo_metrics) / max(1, len(repo_metrics)), 1) if repo_metrics else 100.0

    usage_rows = db.query(AIUsageMetric).filter(AIUsageMetric.organization_id == org_id, AIUsageMetric.created_at >= since).all()
    total_tokens = sum(u.input_tokens + u.output_tokens for u in usage_rows)
    total_cost = round(sum(u.estimated_cost_usd for u in usage_rows), 4)

    # Trend series grouped by date
    trend_map: dict[str, dict] = {}
    for r in reviews:
        day = r.created_at.strftime("%Y-%m-%d")
        entry = trend_map.setdefault(day, {"date": day, "reviews": 0, "findings": 0, "critical": 0})
        entry["reviews"] += 1
        entry["findings"] += r.total_findings
        entry["critical"] += r.critical_count

    return {
        "kpis": {
            "connected_repositories": repos_q.count(),
            "pull_requests_analyzed": prs_q.count(),
            "total_reviews": len(reviews),
            "total_findings": len(findings),
            "critical_vulnerabilities": sum(1 for s in sec_findings if s.severity == "critical"),
            "security_issues": len(sec_findings),
            "bugs_detected": sum(1 for f in findings if f.category != "security"),
            "avg_review_duration_ms": avg_duration,
            "acceptance_rate": round(accepted_fb / max(1, total_fb), 3) if total_fb else 0.0,
            "false_positive_rate": round(fp_fb / max(1, total_fb), 3) if total_fb else 0.0,
            "repository_health": avg_health,
            "total_ai_tokens": total_tokens,
            "estimated_ai_cost_usd": total_cost,
        },
        "trends": sorted(trend_map.values(), key=lambda x: x["date"]),
        "severity_breakdown": [
            {"severity": sev, "count": sum(1 for f in findings if f.severity == sev)}
            for sev in ("critical", "high", "medium", "low")
        ],
    }


@router.get("/ai-usage")
def get_ai_usage_observability(
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(AIUsageMetric)
        .filter(AIUsageMetric.organization_id == ctx.organization.id)
        .order_by(AIUsageMetric.created_at.desc())
        .limit(200)
        .all()
    )
    by_model: dict[str, dict] = {}
    for u in rows:
        agg = by_model.setdefault(
            u.model_name,
            {
                "model_name": u.model_name,
                "provider": u.provider,
                "requests": 0,
                "failures": 0,
                "retries": 0,
                "input_tokens": 0,
                "output_tokens": 0,
                "avg_latency_ms": 0,
                "total_cost_usd": 0.0,
                "_lat_sum": 0,
            },
        )
        agg["requests"] += 1
        if not u.success:
            agg["failures"] += 1
        agg["retries"] += u.retry_count
        agg["input_tokens"] += u.input_tokens
        agg["output_tokens"] += u.output_tokens
        agg["_lat_sum"] += u.latency_ms
        agg["total_cost_usd"] = round(agg["total_cost_usd"] + u.estimated_cost_usd, 6)

    models_summary = []
    for agg in by_model.values():
        agg["avg_latency_ms"] = round(agg["_lat_sum"] / max(1, agg["requests"]), 1)
        del agg["_lat_sum"]
        models_summary.append(agg)

    evals = (
        db.query(ModelEvaluationRecord)
        .filter(ModelEvaluationRecord.organization_id == ctx.organization.id)
        .order_by(ModelEvaluationRecord.created_at.desc())
        .limit(10)
        .all()
    )

    llm_client = LLMClient()
    return {
        "llm_configured": llm_client.is_configured,
        "active_provider": llm_client.provider,
        "default_model": llm_client.default_model,
        "fallback_model": llm_client.fallback_model,
        "supported_models": llm_client.list_supported_models(),
        "models_summary": models_summary,
        "recent_calls": [
            {
                "id": r.id,
                "provider": r.provider,
                "model_name": r.model_name,
                "operation": r.operation,
                "input_tokens": r.input_tokens,
                "output_tokens": r.output_tokens,
                "latency_ms": r.latency_ms,
                "estimated_cost_usd": r.estimated_cost_usd,
                "retry_count": r.retry_count,
                "success": r.success,
                "error_message": r.error_message,
                "created_at": r.created_at,
            }
            for r in rows[:30]
        ],
        "evaluations": [
            {
                "id": e.id,
                "model_name": e.model_name,
                "total_findings": e.total_findings,
                "precision_score": e.precision_score,
                "acceptance_rate": e.acceptance_rate,
                "false_positive_rate": e.false_positive_rate,
                "created_at": e.created_at,
            }
            for e in evals
        ],
    }


@router.get("/policies")
def list_quality_policies(ctx: OrgContext = Depends(get_org_context), db: Session = Depends(get_db)):
    items = (
        db.query(QualityGatePolicy)
        .filter(QualityGatePolicy.organization_id == ctx.organization.id)
        .order_by(QualityGatePolicy.created_at.desc())
        .all()
    )
    return {
        "items": [
            {
                "id": p.id,
                "name": p.name,
                "repository_id": p.repository_id,
                "is_enabled": p.is_enabled,
                "block_on_critical": p.block_on_critical,
                "block_on_high_security": p.block_on_high_security,
                "max_risk_score": p.max_risk_score,
                "require_tests_for_high_risk": p.require_tests_for_high_risk,
                "require_review_approval": p.require_review_approval,
                "rerun_on_push": p.rerun_on_push,
            }
            for p in items
        ]
    }


@router.post("/policies", status_code=201)
def create_quality_policy(
    payload: PolicyCreateRequest,
    ctx: OrgContext = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    policy = QualityGatePolicy(
        organization_id=ctx.organization.id,
        repository_id=payload.repository_id,
        name=payload.name.strip(),
        is_enabled=payload.is_enabled,
        block_on_critical=payload.block_on_critical,
        block_on_high_security=payload.block_on_high_security,
        max_risk_score=payload.max_risk_score,
        require_tests_for_high_risk=payload.require_tests_for_high_risk,
        require_review_approval=payload.require_review_approval,
        rerun_on_push=payload.rerun_on_push,
    )
    db.add(policy)
    record_audit_log(
        db,
        action="policy.created",
        resource_type="quality_gate_policy",
        resource_id=policy.id,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        metadata={"name": policy.name},
    )
    db.commit()
    db.refresh(policy)
    return {"id": policy.id, "name": policy.name, "is_enabled": policy.is_enabled}


@router.patch("/policies/{policy_id}")
def toggle_quality_policy(
    policy_id: str,
    payload: PolicyCreateRequest,
    ctx: OrgContext = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    policy = (
        db.query(QualityGatePolicy)
        .filter(
            QualityGatePolicy.id == policy_id,
            QualityGatePolicy.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not policy:
        raise AppException(status_code=404, detail="Policy not found.", code="policy_not_found")
    policy.name = payload.name.strip()
    policy.is_enabled = payload.is_enabled
    policy.block_on_critical = payload.block_on_critical
    policy.block_on_high_security = payload.block_on_high_security
    policy.max_risk_score = payload.max_risk_score
    policy.require_tests_for_high_risk = payload.require_tests_for_high_risk
    policy.require_review_approval = payload.require_review_approval
    policy.rerun_on_push = payload.rerun_on_push
    db.commit()
    return {"id": policy.id, "is_enabled": policy.is_enabled}


@router.get("/notifications")
def list_notifications(ctx: OrgContext = Depends(get_org_context), db: Session = Depends(get_db)):
    items = (
        db.query(Notification)
        .filter(Notification.organization_id == ctx.organization.id)
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )
    return {
        "items": [
            {
                "id": n.id,
                "title": n.title,
                "message": n.message,
                "level": n.level,
                "link": n.link,
                "is_read": n.is_read,
                "created_at": n.created_at,
            }
            for n in items
        ],
        "unread_count": sum(1 for n in items if not n.is_read),
    }


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: str,
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
):
    notif = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.organization_id == ctx.organization.id)
        .first()
    )
    if notif:
        notif.is_read = True
        db.commit()
    return {"status": "ok"}


@router.get("/audit-logs")
def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=200),
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
):
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.organization_id == ctx.organization.id)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
        .all()
    )
    return {
        "items": [
            {
                "id": log.id,
                "action": log.action,
                "resource_type": log.resource_type,
                "resource_id": log.resource_id,
                "actor_user_id": log.actor_user_id,
                "ip_address": log.ip_address,
                "metadata": log.metadata_json or {},
                "created_at": log.created_at,
            }
            for log in logs
        ]
    }
