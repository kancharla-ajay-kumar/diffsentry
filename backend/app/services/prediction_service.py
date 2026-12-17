from typing import Any, Optional
from sqlalchemy.orm import Session

from app.models.github import ChangedFile, PullRequest, Repository
from app.models.intelligence import BugPrediction, FileMetric, RepositoryMetric, ReviewFinding


def calculate_pr_bug_prediction(
    db: Session,
    *,
    repo: Repository,
    pr: PullRequest,
) -> BugPrediction:
    changed_files = (
        db.query(ChangedFile)
        .filter(ChangedFile.pull_request_id == pr.id)
        .all()
    )
    file_metrics = {
        fm.file_path: fm
        for fm in db.query(FileMetric).filter(FileMetric.repository_id == repo.id).all()
    }
    prior_findings_count = (
        db.query(ReviewFinding)
        .filter(ReviewFinding.pull_request_id == pr.id)
        .count()
    )

    total_churn = (pr.additions or 0) + (pr.deletions or 0)
    if not total_churn and changed_files:
        total_churn = sum((cf.additions or 0) + (cf.deletions or 0) for cf in changed_files)

    files_touched = max(pr.changed_files_count or 0, len(changed_files))
    avg_complexity = 2.0
    avg_churn_hist = 0.0
    avg_bug_fixes = 0.0
    max_contributors = 1
    dep_fanout = 0

    matched = [file_metrics[cf.filename] for cf in changed_files if cf.filename in file_metrics]
    if matched:
        avg_complexity = sum(m.complexity_score for m in matched) / len(matched)
        avg_churn_hist = sum(m.churn_count for m in matched) / len(matched)
        avg_bug_fixes = sum(m.historical_bug_fixes for m in matched) / len(matched)
        max_contributors = max(m.contributor_count for m in matched)
        dep_fanout = sum(len(m.dependencies_json or []) for m in matched)

    # Explainable transparent baseline weighted model (0..100)
    churn_signal = min(30.0, total_churn / 25.0)
    scope_signal = min(15.0, files_touched * 2.2)
    complexity_signal = min(20.0, avg_complexity * 1.6)
    history_signal = min(20.0, avg_bug_fixes * 5.0 + avg_churn_hist * 0.8)
    coupling_signal = min(15.0, dep_fanout * 0.7 + max(0, max_contributors - 1) * 1.5 + prior_findings_count * 2.5)

    pr_score = round(min(99.0, churn_signal + scope_signal + complexity_signal + history_signal + coupling_signal), 2)
    regression_likelihood = round(min(0.98, pr_score / 105.0), 3)

    factors = [
        {"factor": "PR Code Churn", "value": total_churn, "contribution": round(churn_signal, 2), "weight": "30%"},
        {"factor": "Changed File Scope", "value": files_touched, "contribution": round(scope_signal, 2), "weight": "15%"},
        {"factor": "AST Cyclomatic Complexity", "value": round(avg_complexity, 2), "contribution": round(complexity_signal, 2), "weight": "20%"},
        {"factor": "Historical Defect & Churn Density", "value": round(avg_bug_fixes + avg_churn_hist, 2), "contribution": round(history_signal, 2), "weight": "20%"},
        {"factor": "Dependency Coupling & Findings", "value": dep_fanout + prior_findings_count, "contribution": round(coupling_signal, 2), "weight": "15%"},
    ]

    # Update PR risk score & repository health
    pr.risk_score = pr_score

    all_repo_preds = (
        db.query(BugPrediction)
        .filter(BugPrediction.repository_id == repo.id)
        .all()
    )
    repo_score = round(
        (sum(p.pr_risk_score for p in all_repo_preds) + pr_score) / (len(all_repo_preds) + 1),
        2,
    )

    prediction = BugPrediction(
        organization_id=repo.organization_id,
        repository_id=repo.id,
        pull_request_id=pr.id,
        file_path=changed_files[0].filename if changed_files else None,
        file_risk_score=round(min(99.0, complexity_signal * 2.5 + churn_signal), 2),
        pr_risk_score=pr_score,
        repo_risk_score=repo_score,
        regression_likelihood=regression_likelihood,
        model_version="explainable-baseline-v1",
        contributing_factors_json=factors,
    )
    db.add(prediction)

    repo_metric = db.query(RepositoryMetric).filter(RepositoryMetric.repository_id == repo.id).first()
    if repo_metric:
        repo_metric.maintainability_score = round(max(10.0, 100.0 - pr_score * 0.45), 2)
        repo_metric.health_score = round((repo_metric.security_score + repo_metric.maintainability_score) / 2.0, 2)

    db.commit()
    db.refresh(prediction)
    return prediction


def build_change_impact_graph(
    db: Session,
    *,
    organization_id: str,
    repository_id: str,
    target_files: Optional[list[str]] = None,
) -> dict[str, Any]:
    metrics = (
        db.query(FileMetric)
        .filter(
            FileMetric.organization_id == organization_id,
            FileMetric.repository_id == repository_id,
        )
        .all()
    )

    nodes = []
    edges = []
    path_set = {m.file_path for m in metrics}
    target_set = set(target_files or [])
    affected_tests = set()
    affected_modules = set()
    affected_apis = set()

    for m in metrics:
        is_target = m.file_path in target_set
        is_test = "test" in m.file_path.lower()
        is_api = any(k in m.file_path.lower() for k in ("route", "api", "controller", "endpoint", "views"))
        nodes.append(
            {
                "id": m.file_path,
                "label": m.file_path.rsplit("/", 1)[-1],
                "language": m.language,
                "complexity": m.complexity_score,
                "loc": m.loc,
                "is_changed": is_target,
                "node_type": "test" if is_test else ("api" if is_api else "module"),
                "symbols": [s.get("name") for s in (m.symbols_json or [])[:10]],
            }
        )

        for dep in (m.dependencies_json or []):
            dep_norm = dep.replace(".", "/")
            matched_target = None
            for candidate in path_set:
                if dep_norm in candidate or candidate.rsplit("/", 1)[-1].rsplit(".", 1)[0] == dep_norm.rsplit("/", 1)[-1]:
                    matched_target = candidate
                    break
            if matched_target and matched_target != m.file_path:
                edges.append({"source": m.file_path, "target": matched_target, "kind": "imports"})
                if matched_target in target_set:
                    affected_modules.add(m.file_path)
                    if is_test:
                        affected_tests.add(m.file_path)
                    if is_api:
                        affected_apis.add(m.file_path)

    # Also match tests by filename convention
    for tf_path in target_set:
        stem = tf_path.rsplit("/", 1)[-1].rsplit(".", 1)[0].lower()
        for m in metrics:
            if "test" in m.file_path.lower() and stem in m.file_path.lower():
                affected_tests.add(m.file_path)
                edges.append({"source": m.file_path, "target": tf_path, "kind": "tests"})

    scope = "high" if len(affected_modules) >= 4 or len(affected_apis) >= 2 else ("medium" if affected_modules else "low")
    return {
        "repository_id": repository_id,
        "target_files": sorted(target_set),
        "nodes": nodes,
        "edges": edges,
        "impact_summary": {
            "scope": scope,
            "affected_modules": sorted(affected_modules),
            "affected_apis": sorted(affected_apis),
            "related_tests": sorted(affected_tests),
            "total_nodes": len(nodes),
            "total_edges": len(edges),
        },
    }
