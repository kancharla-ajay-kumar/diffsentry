import logging
from app.core.database import SessionLocal
from app.models.github import PullRequest, Repository
from app.models.governance import BackgroundJob
from app.models.intelligence import Review
from app.ai.review_engine import run_pull_request_review
from app.services.prediction_service import calculate_pr_bug_prediction
from app.workers.celery_app import celery_app

logger = logging.getLogger("diffsentry.worker")


@celery_app.task(bind=True, name="diffsentry.run_pr_review", max_retries=3)
def execute_pr_review_task(self, review_id: str, job_id: str | None = None, publish_to_github: bool = False):
    db = SessionLocal()
    try:
        review = db.query(Review).filter(Review.id == review_id).first()
        if not review:
            return {"status": "not_found"}

        pr = db.query(PullRequest).filter(PullRequest.id == review.pull_request_id).first()
        repo = db.query(Repository).filter(Repository.id == review.repository_id).first()
        if not pr or not repo:
            review.status = "failed"
            db.commit()
            return {"status": "missing_pr_or_repo"}

        if job_id:
            job = db.query(BackgroundJob).filter(BackgroundJob.id == job_id).first()
            if job:
                job.status = "running"
                db.commit()

        run_pull_request_review(
            db,
            review=review,
            pr=pr,
            repo=repo,
            publish_to_github=publish_to_github,
        )
        calculate_pr_bug_prediction(db, repo=repo, pr=pr)

        if job_id:
            job = db.query(BackgroundJob).filter(BackgroundJob.id == job_id).first()
            if job:
                job.status = "completed"
                job.result_json = {"review_id": review.id, "findings": review.total_findings}
                db.commit()

        return {"status": "completed", "review_id": review.id, "findings": review.total_findings}
    except Exception as exc:
        logger.exception("PR review task failed: %s", exc)
        if job_id:
            job = db.query(BackgroundJob).filter(BackgroundJob.id == job_id).first()
            if job:
                job.status = "failed"
                job.error_message = str(exc)[:1000]
                job.retry_count += 1
                db.commit()
        raise self.retry(exc=exc)
    finally:
        db.close()
