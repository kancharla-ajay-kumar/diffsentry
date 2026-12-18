from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.core.security import decrypt_secret
from app.integrations.github_client import GitHubClient
from app.models.github import (
    ChangedFile,
    PullRequest,
    PullRequestCommit,
    Repository,
    RepositoryConnection,
)
from app.models.intelligence import DependencyRecord, SBOMRecord
from app.security.scanner import (
    build_cyclonedx_sbom,
    parse_dependencies_from_manifest,
    query_osv_vulnerabilities,
)
from app.embeddings.indexer import index_repository_files


def get_github_client_for_repo(db: Session, repo: Repository, fallback_user_token: Optional[str] = None) -> GitHubClient:
    if repo.connection_id:
        conn = db.query(RepositoryConnection).filter(RepositoryConnection.id == repo.connection_id).first()
        if conn and conn.is_active:
            tok = decrypt_secret(conn.encrypted_access_token)
            if tok:
                return GitHubClient(tok)
    return GitHubClient(fallback_user_token)


def import_github_repository(
    db: Session,
    *,
    organization_id: str,
    full_name: str,
    connection_id: Optional[str] = None,
    token: Optional[str] = None,
) -> Repository:
    existing = (
        db.query(Repository)
        .filter(Repository.organization_id == organization_id, Repository.full_name == full_name)
        .first()
    )
    if existing and existing.is_active:
        return existing

    client = GitHubClient(token)
    try:
        gh_repo = client.get_repo(full_name)
        branches = [b["name"] for b in client.list_branches(full_name)]
    except Exception as exc:
        raise AppException(
            status_code=400,
            detail=f"Unable to fetch repository '{full_name}' from GitHub: {exc}",
            code="github_repo_fetch_failed",
        )

    if existing:
        existing.is_active = True
        existing.connection_id = connection_id or existing.connection_id
        existing.default_branch = gh_repo.get("default_branch", "main")
        existing.branches_json = branches
        existing.last_synced_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(existing)
        return existing

    repo = Repository(
        organization_id=organization_id,
        connection_id=connection_id,
        github_repo_id=gh_repo.get("id"),
        name=gh_repo["name"],
        full_name=gh_repo["full_name"],
        owner_login=gh_repo["owner"]["login"],
        default_branch=gh_repo.get("default_branch", "main"),
        language=gh_repo.get("language"),
        is_private=bool(gh_repo.get("private", False)),
        description=gh_repo.get("description"),
        html_url=gh_repo.get("html_url"),
        branches_json=branches,
        is_active=True,
        last_synced_at=datetime.now(timezone.utc),
    )
    db.add(repo)
    db.commit()
    db.refresh(repo)
    return repo


def sync_repository_data(db: Session, repo: Repository, token: Optional[str] = None) -> dict:
    client = get_github_client_for_repo(db, repo, fallback_user_token=token)
    branches = client.list_branches(repo.full_name)
    repo.branches_json = [b["name"] for b in branches]

    gh_pulls = client.list_pull_requests(repo.full_name, state="all", per_page=20)
    synced_prs = 0
    for item in gh_pulls:
        pr_num = item["number"]
        pr_obj = (
            db.query(PullRequest)
            .filter(PullRequest.repository_id == repo.id, PullRequest.number == pr_num)
            .first()
        )
        pr_detail = client.get_pull_request(repo.full_name, pr_num)
        if not pr_obj:
            pr_obj = PullRequest(
                organization_id=repo.organization_id,
                repository_id=repo.id,
                github_pr_id=item.get("id"),
                number=pr_num,
                title=item["title"][:500],
                body=item.get("body"),
                state=item.get("state", "open"),
                author_login=(item.get("user") or {}).get("login", "unknown"),
                base_branch=item["base"]["ref"],
                head_branch=item["head"]["ref"],
                base_sha=item["base"].get("sha"),
                head_sha=item["head"].get("sha"),
                html_url=item.get("html_url"),
                additions=int(pr_detail.get("additions", 0)),
                deletions=int(pr_detail.get("deletions", 0)),
                changed_files_count=int(pr_detail.get("changed_files", 0)),
            )
            db.add(pr_obj)
            db.flush()
        else:
            pr_obj.title = item["title"][:500]
            pr_obj.body = item.get("body")
            pr_obj.state = item.get("state", "open")
            pr_obj.head_sha = item["head"].get("sha")
            pr_obj.additions = int(pr_detail.get("additions", 0))
            pr_obj.deletions = int(pr_detail.get("deletions", 0))
            pr_obj.changed_files_count = int(pr_detail.get("changed_files", 0))

        # Sync commits and changed files for open/recent PRs
        if synced_prs < 10:
            for c in client.list_pr_commits(repo.full_name, pr_num)[:25]:
                sha = c["sha"]
                if not db.query(PullRequestCommit).filter(
                    PullRequestCommit.pull_request_id == pr_obj.id, PullRequestCommit.sha == sha
                ).first():
                    commit_meta = c.get("commit") or {}
                    author_meta = commit_meta.get("author") or {}
                    db.add(
                        PullRequestCommit(
                            organization_id=repo.organization_id,
                            pull_request_id=pr_obj.id,
                            sha=sha,
                            message=commit_meta.get("message", ""),
                            author_name=author_meta.get("name", "unknown"),
                            author_email=author_meta.get("email"),
                        )
                    )
            for f in client.list_pr_files(repo.full_name, pr_num)[:50]:
                cf = (
                    db.query(ChangedFile)
                    .filter(ChangedFile.pull_request_id == pr_obj.id, ChangedFile.filename == f["filename"])
                    .first()
                )
                if cf:
                    cf.status = f.get("status", "modified")
                    cf.additions = int(f.get("additions", 0))
                    cf.deletions = int(f.get("deletions", 0))
                    cf.patch = f.get("patch")
                else:
                    db.add(
                        ChangedFile(
                            organization_id=repo.organization_id,
                            pull_request_id=pr_obj.id,
                            filename=f["filename"],
                            status=f.get("status", "modified"),
                            additions=int(f.get("additions", 0)),
                            deletions=int(f.get("deletions", 0)),
                            patch=f.get("patch"),
                        )
                    )
        synced_prs += 1

    # Fetch dependency manifests first, then source code files for indexing
    tree = client.get_repo_tree(repo.full_name, repo.default_branch)
    code_files: dict[str, str] = {}
    discovered_deps: list[dict] = []
    manifest_paths = [
        e.get("path", "")
        for e in tree
        if e.get("type") == "blob" and e.get("path", "").endswith(("requirements.txt", "package.json"))
    ]
    for path in manifest_paths[:10]:
        manifest_content = client.get_file_content(repo.full_name, path, ref=repo.default_branch)
        if manifest_content:
            discovered_deps.extend(parse_dependencies_from_manifest(path, manifest_content))

    for entry in tree:
        if entry.get("type") != "blob":
            continue
        path = entry.get("path", "")
        if path.endswith((".py", ".js", ".jsx", ".ts", ".tsx")) and len(code_files) < 35:
            content = client.get_file_content(repo.full_name, path, ref=repo.default_branch)
            if content:
                code_files[path] = content

    index_stats = {"indexed_files": 0, "skipped_files": 0, "chunks_created": 0}
    if code_files:
        index_stats = index_repository_files(
            db, organization_id=repo.organization_id, repository_id=repo.id, files=code_files
        )
        repo.last_indexed_at = datetime.now(timezone.utc)

    if discovered_deps:
        osv_results = query_osv_vulnerabilities(discovered_deps)
        osv_map = {(r["package_name"], r["current_version"]): r["vulns"] for r in osv_results}
        db.query(DependencyRecord).filter(DependencyRecord.repository_id == repo.id).delete()
        for dep in discovered_deps:
            vulns = osv_map.get((dep["package_name"], dep["current_version"]), [])
            risk = "critical" if any("CRITICAL" in str(v).upper() for v in vulns) else ("high" if vulns else "low")
            db.add(
                DependencyRecord(
                    organization_id=repo.organization_id,
                    repository_id=repo.id,
                    ecosystem=dep["ecosystem"],
                    package_name=dep["package_name"],
                    current_version=dep["current_version"],
                    risk_level=risk,
                    vulnerabilities_json=vulns,
                    manifest_path=dep["manifest_path"],
                )
            )
        sbom = build_cyclonedx_sbom(repo.full_name, discovered_deps)
        db.add(
            SBOMRecord(
                organization_id=repo.organization_id,
                repository_id=repo.id,
                format="CycloneDX-1.5",
                component_count=len(discovered_deps),
                document_json=sbom,
            )
        )

    repo.last_synced_at = datetime.now(timezone.utc)
    db.commit()
    return {
        "repository": repo.full_name,
        "branches": len(repo.branches_json),
        "pull_requests_synced": synced_prs,
        "index_stats": index_stats,
        "dependencies_scanned": len(discovered_deps),
    }
