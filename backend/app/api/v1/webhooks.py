import json
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Request
from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.core.database import get_db
from app.core.exceptions import AppException
from app.integrations.github_client import verify_github_signature
from app.models.github import PullRequest, Repository, WebhookEvent
from app.models.governance import BackgroundJob
from app.models.intelligence import Review
from app.services.github_service import sync_repository_data

router = APIRouter(prefix="/webhooks", tags=["GitHub Webhooks"])


@router.post("/github", status_code=202)
async def github_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_github_event: str = Header(..., alias="X-GitHub-Event"),
    x_github_delivery: str = Header(..., alias="X-GitHub-Delivery"),
    x_hub_signature_256: Optional[str] = Header(default=None, alias="X-Hub-Signature-256"),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    raw_body = await request.body()

    if not settings.GITHUB_WEBHOOK_SECRET:
        raise AppException(status_code=503, detail="Webhook secret is not configured.", code="webhook_unconfigured")

    if not verify_github_signature(raw_body, x_hub_signature_256, settings.GITHUB_WEBHOOK_SECRET):
        raise AppException(status_code=401, detail="Invalid GitHub webhook signature.", code="invalid_signature")

    # Deduplicate by X-GitHub-Delivery
    existing = db.query(WebhookEvent).filter(WebhookEvent.delivery_id == x_github_delivery).first()
    if existing:
        return {"status": "duplicate_ignored", "delivery_id": x_github_delivery}

    payload = json.loads(raw_body.decode("utf-8"))
    repo_full_name = (payload.get("repository") or {}).get("full_name")
    action = payload.get("action")

    repo = None
    if repo_full_name:
        repo = (
            db.query(Repository)
            .filter(Repository.full_name == repo_full_name, Repository.is_active.is_(True))
            .first()
        )

    event_row = WebhookEvent(
        organization_id=repo.organization_id if repo else None,
        delivery_id=x_github_delivery,
        event_type=x_github_event,
        action=action,
        repository_full_name=repo_full_name,
        signature_valid=True,
        status="accepted",
        payload_json={"action": action, "repository": repo_full_name},
    )
    db.add(event_row)
    db.commit()

    if not repo:
        return {"status": "accepted_untracked_repo", "delivery_id": x_github_delivery}

    if x_github_event == "pull_request" and action in {"opened", "synchronize", "reopened", "closed"}:
        pr_data = payload.get("pull_request") or {}
        pr_num = pr_data.get("number")
        if pr_num:
            pr_obj = (
                db.query(PullRequest)
                .filter(PullRequest.repository_id == repo.id, PullRequest.number == pr_num)
                .first()
            )
            if not pr_obj:
                pr_obj = PullRequest(
                    organization_id=repo.organization_id,
                    repository_id=repo.id,
                    github_pr_id=pr_data.get("id"),
                    number=pr_num,
                    title=pr_data.get("title", f"PR #{pr_num}")[:500],
                    body=pr_data.get("body"),
                    state=pr_data.get("state", "open"),
                    author_login=(pr_data.get("user") or {}).get("login", "unknown"),
                    base_branch=(pr_data.get("base") or {}).get("ref", "main"),
                    head_branch=(pr_data.get("head") or {}).get("ref", "feature"),
                    base_sha=(pr_data.get("base") or {}).get("sha"),
                    head_sha=(pr_data.get("head") or {}).get("sha"),
                    html_url=pr_data.get("html_url"),
                    additions=int(pr_data.get("additions", 0)),
                    deletions=int(pr_data.get("deletions", 0)),
                    changed_files_count=int(pr_data.get("changed_files", 0)),
                )
                db.add(pr_obj)
                db.flush()
            else:
                pr_obj.state = pr_data.get("state", pr_obj.state)
                pr_obj.head_sha = (pr_data.get("head") or {}).get("sha") or pr_obj.head_sha
                pr_obj.title = pr_data.get("title", pr_obj.title)[:500]

            if action in {"opened", "synchronize", "reopened"}:
                review = Review(
                    organization_id=repo.organization_id,
                    repository_id=repo.id,
                    pull_request_id=pr_obj.id,
                    head_sha=pr_obj.head_sha,
                    status="queued",
                )
                db.add(review)
                db.flush()
                job = BackgroundJob(
                    organization_id=repo.organization_id,
                    job_type="webhook_pr_review",
                    status="queued",
                    payload_json={"review_id": review.id, "delivery_id": x_github_delivery},
                )
                db.add(job)
                db.commit()
                try:
                    from app.workers.tasks import execute_pr_review_task
                    if settings.CELERY_TASK_ALWAYS_EAGER:
                        background_tasks.add_task(execute_pr_review_task, review.id, job.id, True)
                    else:
                        task = execute_pr_review_task.delay(review.id, job.id, True)
                        job.task_id = task.id
                        db.commit()
                except Exception:
                    pass
                return {"status": "queued_review", "review_id": review.id, "delivery_id": x_github_delivery}

            db.commit()
            return {"status": "pr_updated", "delivery_id": x_github_delivery}

    if x_github_event == "push":
        try:
            sync_repository_data(db, repo)
        except Exception:
            pass
        return {"status": "push_processed", "delivery_id": x_github_delivery}

    return {"status": "processed", "event": x_github_event, "delivery_id": x_github_delivery}
