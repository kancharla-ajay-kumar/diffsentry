from typing import Optional
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai.review_engine import generate_fix_assistant_patch, run_pull_request_review
from app.api.deps import OrgContext, get_org_context, require_role
from app.core.database import get_db
from app.core.exceptions import AppException
from app.models.github import ChangedFile, PullRequest, PullRequestCommit, Repository
from app.models.governance import BackgroundJob, ReviewFeedback
from app.models.intelligence import BugPrediction, Review, ReviewFinding
from app.services.audit_service import record_audit_log
from app.services.prediction_service import calculate_pr_bug_prediction
from app.services.quality_gate_service import recompute_evaluation_metrics

router = APIRouter(prefix="/pull-requests", tags=["Pull Requests & AI Reviews"])


class TriggerReviewRequest(BaseModel):
    model_name: Optional[str] = None
    publish_to_github: bool = False
    async_mode: bool = False


class FindingFeedbackRequest(BaseModel):
    verdict: str = Field(pattern="^(accepted|rejected|fixed|false_positive|duplicate)$")
    comment: Optional[str] = None


class FixPatchRequest(BaseModel):
    alternative: bool = False


@router.get("")
def list_pull_requests(
    repository_id: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
):
    q = db.query(PullRequest, Repository.full_name).join(
        Repository, PullRequest.repository_id == Repository.id
    ).filter(PullRequest.organization_id == ctx.organization.id)

    if repository_id:
        q = q.filter(PullRequest.repository_id == repository_id)
    if state:
        q = q.filter(PullRequest.state == state)
    if search:
        q = q.filter(PullRequest.title.ilike(f"%{search}%"))

    total = q.count()
    rows = q.order_by(PullRequest.updated_at.desc()).offset((page - 1) * page_size).limit(page_size).all()

    items = []
    for pr, repo_name in rows:
        latest_review = (
            db.query(Review)
            .filter(Review.pull_request_id == pr.id)
            .order_by(Review.created_at.desc())
            .first()
        )
        items.append(
            {
                "id": pr.id,
                "repository_id": pr.repository_id,
                "repository_full_name": repo_name,
                "number": pr.number,
                "title": pr.title,
                "state": pr.state,
                "author_login": pr.author_login,
                "base_branch": pr.base_branch,
                "head_branch": pr.head_branch,
                "additions": pr.additions,
                "deletions": pr.deletions,
                "changed_files_count": pr.changed_files_count,
                "risk_score": pr.risk_score,
                "latest_review": {
                    "id": latest_review.id,
                    "status": latest_review.status,
                    "total_findings": latest_review.total_findings,
                    "quality_gate_status": latest_review.quality_gate_status,
                }
                if latest_review
                else None,
                "created_at": pr.created_at,
            }
        )
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/{pr_id}")
def get_pull_request_details(
    pr_id: str,
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
):
    pr = (
        db.query(PullRequest)
        .filter(PullRequest.id == pr_id, PullRequest.organization_id == ctx.organization.id)
        .first()
    )
    if not pr:
        raise AppException(status_code=404, detail="Pull request not found.", code="pr_not_found")

    repo = db.query(Repository).filter(Repository.id == pr.repository_id).first()
    commits = db.query(PullRequestCommit).filter(PullRequestCommit.pull_request_id == pr.id).all()
    changed_files = db.query(ChangedFile).filter(ChangedFile.pull_request_id == pr.id).all()
    reviews = (
        db.query(Review)
        .filter(Review.pull_request_id == pr.id)
        .order_by(Review.created_at.desc())
        .all()
    )
    findings = (
        db.query(ReviewFinding)
        .filter(ReviewFinding.pull_request_id == pr.id)
        .order_by(ReviewFinding.created_at.desc())
        .all()
    )
    prediction = (
        db.query(BugPrediction)
        .filter(BugPrediction.pull_request_id == pr.id)
        .order_by(BugPrediction.created_at.desc())
        .first()
    )

    return {
        "pull_request": {
            "id": pr.id,
            "repository_id": pr.repository_id,
            "repository_full_name": repo.full_name if repo else "",
            "number": pr.number,
            "title": pr.title,
            "body": pr.body,
            "state": pr.state,
            "author_login": pr.author_login,
            "base_branch": pr.base_branch,
            "head_branch": pr.head_branch,
            "html_url": pr.html_url,
            "additions": pr.additions,
            "deletions": pr.deletions,
            "changed_files_count": pr.changed_files_count,
            "risk_score": pr.risk_score,
            "created_at": pr.created_at,
        },
        "commits": [
            {"id": c.id, "sha": c.sha, "message": c.message, "author_name": c.author_name}
            for c in commits
        ],
        "changed_files": [
            {
                "id": f.id,
                "filename": f.filename,
                "status": f.status,
                "additions": f.additions,
                "deletions": f.deletions,
                "patch": f.patch,
                "content_snippet": f.content_snippet,
            }
            for f in changed_files
        ],
        "reviews": [
            {
                "id": r.id,
                "status": r.status,
                "summary": r.summary,
                "model_used": r.model_used,
                "duration_ms": r.duration_ms,
                "total_findings": r.total_findings,
                "critical_count": r.critical_count,
                "high_count": r.high_count,
                "quality_gate_status": r.quality_gate_status,
                "github_published": r.github_published,
                "created_at": r.created_at,
                "completed_at": r.completed_at,
            }
            for r in reviews
        ],
        "findings": [
            {
                "id": fn.id,
                "review_id": fn.review_id,
                "title": fn.title,
                "description": fn.description,
                "file_path": fn.file_path,
                "line_start": fn.line_start,
                "line_end": fn.line_end,
                "severity": fn.severity,
                "confidence": fn.confidence,
                "category": fn.category,
                "source_type": fn.source_type,
                "evidence_verified": fn.evidence_verified,
                "code_evidence": fn.code_evidence,
                "explanation": fn.explanation,
                "impact": fn.impact,
                "suggested_fix": fn.suggested_fix,
                "suggested_tests": fn.suggested_tests_json or [],
                "status": fn.status,
            }
            for fn in findings
        ],
        "prediction": {
            "pr_risk_score": prediction.pr_risk_score,
            "regression_likelihood": prediction.regression_likelihood,
            "model_version": prediction.model_version,
            "contributing_factors": prediction.contributing_factors_json,
        }
        if prediction
        else None,
    }


@router.post("/{pr_id}/reviews", status_code=201)
def trigger_pr_review(
    pr_id: str,
    payload: TriggerReviewRequest,
    ctx: OrgContext = Depends(require_role("developer")),
    db: Session = Depends(get_db),
):
    pr = (
        db.query(PullRequest)
        .filter(PullRequest.id == pr_id, PullRequest.organization_id == ctx.organization.id)
        .first()
    )
    if not pr:
        raise AppException(status_code=404, detail="Pull request not found.", code="pr_not_found")
    repo = db.query(Repository).filter(Repository.id == pr.repository_id).first()

    review = Review(
        organization_id=ctx.organization.id,
        repository_id=repo.id,
        pull_request_id=pr.id,
        triggered_by_id=ctx.user.id,
        head_sha=pr.head_sha,
        status="queued",
    )
    db.add(review)
    db.flush()

    record_audit_log(
        db,
        action="review.triggered",
        resource_type="review",
        resource_id=review.id,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        metadata={"pr_id": pr.id},
    )
    db.commit()

    if payload.async_mode:
        job = BackgroundJob(
            organization_id=ctx.organization.id,
            job_type="pr_review",
            status="queued",
            payload_json={"review_id": review.id, "pr_id": pr.id},
        )
        db.add(job)
        db.commit()
        from app.workers.tasks import execute_pr_review_task
        task = execute_pr_review_task.delay(review.id, job.id, payload.publish_to_github)
        job.task_id = task.id
        db.commit()
        return {"review_id": review.id, "status": "queued", "job_id": job.id}

    completed = run_pull_request_review(
        db,
        review=review,
        pr=pr,
        repo=repo,
        model_override=payload.model_name,
        publish_to_github=payload.publish_to_github,
    )
    prediction = calculate_pr_bug_prediction(db, repo=repo, pr=pr)
    return {
        "review_id": completed.id,
        "status": completed.status,
        "total_findings": completed.total_findings,
        "quality_gate_status": completed.quality_gate_status,
        "pr_risk_score": prediction.pr_risk_score,
    }


@router.get("/reviews/{review_id}")
def get_review_viewer(
    review_id: str,
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
):
    review = (
        db.query(Review)
        .filter(Review.id == review_id, Review.organization_id == ctx.organization.id)
        .first()
    )
    if not review:
        raise AppException(status_code=404, detail="Review not found.", code="review_not_found")
    pr = db.query(PullRequest).filter(PullRequest.id == review.pull_request_id).first()
    changed_files = db.query(ChangedFile).filter(ChangedFile.pull_request_id == review.pull_request_id).all()
    findings = db.query(ReviewFinding).filter(ReviewFinding.review_id == review.id).all()

    return {
        "review": {
            "id": review.id,
            "status": review.status,
            "summary": review.summary,
            "model_used": review.model_used,
            "duration_ms": review.duration_ms,
            "total_findings": review.total_findings,
            "critical_count": review.critical_count,
            "high_count": review.high_count,
            "quality_gate_status": review.quality_gate_status,
            "created_at": review.created_at,
        },
        "pull_request": {"id": pr.id, "number": pr.number, "title": pr.title} if pr else None,
        "changed_files": [
            {"id": f.id, "filename": f.filename, "status": f.status, "patch": f.patch}
            for f in changed_files
        ],
        "findings": [
            {
                "id": fn.id,
                "title": fn.title,
                "description": fn.description,
                "file_path": fn.file_path,
                "line_start": fn.line_start,
                "line_end": fn.line_end,
                "severity": fn.severity,
                "confidence": fn.confidence,
                "category": fn.category,
                "source_type": fn.source_type,
                "evidence_verified": fn.evidence_verified,
                "code_evidence": fn.code_evidence,
                "explanation": fn.explanation,
                "impact": fn.impact,
                "suggested_fix": fn.suggested_fix,
                "suggested_tests": fn.suggested_tests_json or [],
                "status": fn.status,
            }
            for fn in findings
        ],
    }


@router.post("/findings/{finding_id}/feedback")
def submit_finding_feedback(
    finding_id: str,
    payload: FindingFeedbackRequest,
    ctx: OrgContext = Depends(require_role("developer")),
    db: Session = Depends(get_db),
):
    finding = (
        db.query(ReviewFinding)
        .filter(ReviewFinding.id == finding_id, ReviewFinding.organization_id == ctx.organization.id)
        .first()
    )
    if not finding:
        raise AppException(status_code=404, detail="Finding not found.", code="finding_not_found")

    fb = ReviewFeedback(
        organization_id=ctx.organization.id,
        finding_id=finding.id,
        user_id=ctx.user.id,
        verdict=payload.verdict,
        comment=payload.comment,
    )
    db.add(fb)
    finding.status = payload.verdict
    db.commit()

    eval_rec = recompute_evaluation_metrics(db, organization_id=ctx.organization.id)
    return {
        "status": "recorded",
        "finding_status": finding.status,
        "evaluation": {
            "precision_score": eval_rec.precision_score,
            "acceptance_rate": eval_rec.acceptance_rate,
            "false_positive_rate": eval_rec.false_positive_rate,
        },
    }


@router.post("/findings/{finding_id}/fix-preview")
def preview_fix_patch(
    finding_id: str,
    payload: FixPatchRequest,
    ctx: OrgContext = Depends(require_role("developer")),
    db: Session = Depends(get_db),
):
    finding = (
        db.query(ReviewFinding)
        .filter(ReviewFinding.id == finding_id, ReviewFinding.organization_id == ctx.organization.id)
        .first()
    )
    if not finding:
        raise AppException(status_code=404, detail="Finding not found.", code="finding_not_found")

    return generate_fix_assistant_patch(
        file_path=finding.file_path,
        original_code=finding.code_evidence or "",
        finding_title=finding.title,
        finding_description=finding.description,
        alternative=payload.alternative,
    )
