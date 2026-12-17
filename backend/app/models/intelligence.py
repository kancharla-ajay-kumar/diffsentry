from datetime import datetime
from typing import Optional
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import EmbeddingVectorType, TimestampMixin, new_uuid


class Review(Base, TimestampMixin):
    __tablename__ = "reviews"
    __table_args__ = (
        Index("ix_reviews_org_status", "organization_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    repository_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    pull_request_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("pull_requests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    triggered_by_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    head_sha: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="queued", nullable=False)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    model_used: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_findings: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    critical_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    high_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    quality_gate_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    github_published: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    findings: Mapped[list["ReviewFinding"]] = relationship(
        back_populates="review", cascade="all, delete-orphan"
    )


class ReviewFinding(Base, TimestampMixin):
    __tablename__ = "review_findings"
    __table_args__ = (
        Index("ix_findings_org_sev", "organization_id", "severity"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    review_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("reviews.id", ondelete="CASCADE"), nullable=False, index=True
    )
    pull_request_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("pull_requests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    file_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    line_start: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    line_end: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    severity: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.75, nullable=False)
    category: Mapped[str] = mapped_column(String(64), default="logic", nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), default="ai_hypothesis", nullable=False)
    evidence_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    code_evidence: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    impact: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    suggested_fix: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    suggested_tests_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False)
    fingerprint: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)

    review: Mapped["Review"] = relationship(back_populates="findings")


class SecurityFinding(Base, TimestampMixin):
    __tablename__ = "security_findings"
    __table_args__ = (
        Index("ix_sec_org_sev", "organization_id", "severity"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    repository_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    pull_request_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("pull_requests.id", ondelete="SET NULL"), nullable=True, index=True
    )
    scanner: Mapped[str] = mapped_column(String(64), nullable=False)
    rule_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    category: Mapped[str] = mapped_column(String(128), nullable=False)
    owasp_category: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    cve_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    severity: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)
    risk_score: Mapped[float] = mapped_column(Float, default=50.0, nullable=False)
    file_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    line_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    evidence: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    remediation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False)


class GeneratedTest(Base, TimestampMixin):
    __tablename__ = "generated_tests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    repository_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    pull_request_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("pull_requests.id", ondelete="SET NULL"), nullable=True
    )
    target_file: Mapped[str] = mapped_column(String(1024), nullable=False)
    test_type: Mapped[str] = mapped_column(String(32), default="unit", nullable=False)
    framework: Mapped[str] = mapped_column(String(64), default="pytest", nullable=False)
    priority: Mapped[str] = mapped_column(String(32), default="high", nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    test_code: Mapped[str] = mapped_column(Text, nullable=False)
    coverage_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    execution_status: Mapped[str] = mapped_column(String(32), default="not_run", nullable=False)
    execution_output: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class BugPrediction(Base, TimestampMixin):
    __tablename__ = "bug_predictions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    repository_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    pull_request_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("pull_requests.id", ondelete="SET NULL"), nullable=True, index=True
    )
    file_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    file_risk_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    pr_risk_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    repo_risk_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    regression_likelihood: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), default="heuristic-baseline-v1", nullable=False)
    contributing_factors_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)


class FileMetric(Base, TimestampMixin):
    __tablename__ = "file_metrics"
    __table_args__ = (
        Index("ix_file_metrics_repo_path", "repository_id", "file_path"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    repository_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    file_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    language: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    loc: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    complexity_score: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    churn_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    change_frequency: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    contributor_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    historical_bug_fixes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    dependencies_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    symbols_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    content_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)


class RepositoryMetric(Base, TimestampMixin):
    __tablename__ = "repository_metrics"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    repository_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    health_score: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    security_score: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    maintainability_score: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    test_coverage_estimate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_files: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_loc: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    open_findings_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    architecture_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class CodeEmbedding(Base, TimestampMixin):
    __tablename__ = "code_embeddings"
    __table_args__ = (
        Index("ix_code_embeddings_repo_file", "repository_id", "file_path"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    repository_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    file_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    symbol_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    symbol_type: Mapped[str] = mapped_column(String(32), default="chunk", nullable=False)
    start_line: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    end_line: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(EmbeddingVectorType(384), nullable=False)


class DependencyRecord(Base, TimestampMixin):
    __tablename__ = "dependency_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    repository_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ecosystem: Mapped[str] = mapped_column(String(64), nullable=False)
    package_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    current_version: Mapped[str] = mapped_column(String(64), nullable=False)
    latest_version: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    license_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    is_direct: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_outdated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(32), default="low", nullable=False)
    vulnerabilities_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    manifest_path: Mapped[str] = mapped_column(String(512), default="requirements.txt", nullable=False)


class SBOMRecord(Base, TimestampMixin):
    __tablename__ = "sbom_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    repository_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    format: Mapped[str] = mapped_column(String(32), default="CycloneDX-1.5", nullable=False)
    component_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    document_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
