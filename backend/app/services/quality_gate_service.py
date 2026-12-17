from sqlalchemy.orm import Session

from app.models.github import PullRequest, Repository
from app.models.governance import ModelEvaluationRecord, QualityGatePolicy, ReviewFeedback
from app.models.intelligence import Review, ReviewFinding, SecurityFinding


def evaluate_quality_gate(
    db: Session,
    *,
    repo: Repository,
    pr: PullRequest,
    review: Review,
) -> tuple[str, list[str]]:
    policies = (
        db.query(QualityGatePolicy)
        .filter(
            QualityGatePolicy.organization_id == repo.organization_id,
            QualityGatePolicy.is_enabled.is_(True),
        )
        .all()
    )
    applicable = [p for p in policies if p.repository_id is None or p.repository_id == repo.id]
    if not applicable:
        return "passed", ["No restrictive quality gate policies enabled."]

    reasons: list[str] = []
    status = "passed"

    high_sec_count = (
        db.query(SecurityFinding)
        .filter(
            SecurityFinding.pull_request_id == pr.id,
            SecurityFinding.severity.in_(["critical", "high"]),
            SecurityFinding.status == "open",
        )
        .count()
    )

    for policy in applicable:
        if policy.block_on_critical and review.critical_count > 0:
            status = "failed"
            reasons.append(f"Policy '{policy.name}': {review.critical_count} critical finding(s) block merge.")
        if policy.block_on_high_security and high_sec_count > 0:
            status = "failed"
            reasons.append(f"Policy '{policy.name}': {high_sec_count} high/critical security vulnerability(ies) detected.")
        if pr.risk_score > policy.max_risk_score:
            if status != "failed":
                status = "warn"
            reasons.append(
                f"Policy '{policy.name}': PR risk score ({pr.risk_score}) exceeds threshold ({policy.max_risk_score})."
            )

    if not reasons:
        reasons.append("All active quality gate checks passed.")
    return status, reasons


def recompute_evaluation_metrics(db: Session, *, organization_id: str, model_name: str = "all") -> ModelEvaluationRecord:
    feedback_rows = (
        db.query(ReviewFeedback, ReviewFinding)
        .join(ReviewFinding, ReviewFeedback.finding_id == ReviewFinding.id)
        .filter(ReviewFeedback.organization_id == organization_id)
        .all()
    )
    total = len(feedback_rows)
    accepted = sum(1 for fb, _ in feedback_rows if fb.verdict in ("accepted", "fixed"))
    rejected = sum(1 for fb, _ in feedback_rows if fb.verdict == "rejected")
    false_pos = sum(1 for fb, _ in feedback_rows if fb.verdict == "false_positive")

    denom = max(1, accepted + false_pos + rejected)
    precision = round(accepted / denom, 3) if total else 0.0
    acceptance_rate = round(accepted / max(1, total), 3) if total else 0.0
    fp_rate = round(false_pos / max(1, total), 3) if total else 0.0

    rec = ModelEvaluationRecord(
        organization_id=organization_id,
        model_name=model_name,
        period_label="live-feedback",
        total_findings=total,
        accepted_count=accepted,
        rejected_count=rejected,
        false_positive_count=false_pos,
        precision_score=precision,
        acceptance_rate=acceptance_rate,
        false_positive_rate=fp_rate,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec
