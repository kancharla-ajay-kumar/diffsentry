from typing import Optional
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, get_org_context, require_role
from app.core.database import get_db
from app.core.exceptions import AppException
from app.models.github import Repository
from app.models.intelligence import GeneratedTest
from app.services.test_gen_service import (
    detect_missing_coverage_gaps,
    execute_test_in_sandbox,
    generate_tests_for_code,
)

router = APIRouter(prefix="/tests", tags=["AI Test Generation"])


class GenerateTestRequest(BaseModel):
    repository_id: str
    pull_request_id: Optional[str] = None
    target_file: str = Field(min_length=1, max_length=1024)
    source_code: str = Field(min_length=1)
    test_type: str = Field(default="unit", pattern="^(unit|integration|edge_case|negative|regression)$")


class UpdateTestRequest(BaseModel):
    test_code: str = Field(min_length=1)


@router.get("")
def list_generated_tests(
    repository_id: Optional[str] = Query(default=None),
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
):
    q = db.query(GeneratedTest).filter(GeneratedTest.organization_id == ctx.organization.id)
    if repository_id:
        q = q.filter(GeneratedTest.repository_id == repository_id)
    items = q.order_by(GeneratedTest.created_at.desc()).limit(50).all()
    return {
        "items": [
            {
                "id": t.id,
                "repository_id": t.repository_id,
                "pull_request_id": t.pull_request_id,
                "target_file": t.target_file,
                "test_type": t.test_type,
                "framework": t.framework,
                "priority": t.priority,
                "title": t.title,
                "test_code": t.test_code,
                "coverage_notes": t.coverage_notes,
                "execution_status": t.execution_status,
                "execution_output": t.execution_output,
                "created_at": t.created_at,
            }
            for t in items
        ]
    }


@router.post("/generate", status_code=201)
def create_generated_test(
    payload: GenerateTestRequest,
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
    rec = generate_tests_for_code(
        db,
        organization_id=ctx.organization.id,
        repository_id=repo.id,
        pull_request_id=payload.pull_request_id,
        target_file=payload.target_file,
        source_code=payload.source_code,
        test_type=payload.test_type,
    )
    return {
        "id": rec.id,
        "title": rec.title,
        "framework": rec.framework,
        "priority": rec.priority,
        "test_code": rec.test_code,
        "coverage_notes": rec.coverage_notes,
        "execution_status": rec.execution_status,
    }


@router.patch("/{test_id}")
def edit_generated_test(
    test_id: str,
    payload: UpdateTestRequest,
    ctx: OrgContext = Depends(require_role("developer")),
    db: Session = Depends(get_db),
):
    rec = (
        db.query(GeneratedTest)
        .filter(GeneratedTest.id == test_id, GeneratedTest.organization_id == ctx.organization.id)
        .first()
    )
    if not rec:
        raise AppException(status_code=404, detail="Generated test not found.", code="test_not_found")
    rec.test_code = payload.test_code
    rec.execution_status = "edited"
    db.commit()
    return {"id": rec.id, "execution_status": rec.execution_status}


@router.post("/{test_id}/execute")
def run_generated_test(
    test_id: str,
    ctx: OrgContext = Depends(require_role("developer")),
    db: Session = Depends(get_db),
):
    rec = (
        db.query(GeneratedTest)
        .filter(GeneratedTest.id == test_id, GeneratedTest.organization_id == ctx.organization.id)
        .first()
    )
    if not rec:
        raise AppException(status_code=404, detail="Generated test not found.", code="test_not_found")
    updated = execute_test_in_sandbox(db, rec)
    return {
        "id": updated.id,
        "execution_status": updated.execution_status,
        "execution_output": updated.execution_output,
    }


@router.get("/coverage-gaps")
def get_coverage_gaps(
    repository_id: str = Query(...),
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
):
    repo = (
        db.query(Repository)
        .filter(Repository.id == repository_id, Repository.organization_id == ctx.organization.id)
        .first()
    )
    if not repo:
        raise AppException(status_code=404, detail="Repository not found.", code="repo_not_found")
    gaps = detect_missing_coverage_gaps(db, organization_id=ctx.organization.id, repository_id=repo.id)
    return {"repository_id": repo.id, "gaps": gaps}
