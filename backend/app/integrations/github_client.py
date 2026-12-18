import hashlib
import hmac
import logging
from typing import Any, Optional

import httpx

from app.config.settings import get_settings

logger = logging.getLogger("diffsentry.github")


def verify_github_signature(payload_body: bytes, signature_header: Optional[str], secret: str) -> bool:
    if not secret or not signature_header:
        return False
    if not signature_header.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(secret.encode("utf-8"), payload_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header)


class GitHubClient:
    def __init__(self, token: Optional[str] = None):
        settings = get_settings()
        self.base_url = settings.GITHUB_API_BASE_URL.rstrip("/")
        self.headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "DiffSentry-Bot/1.0",
        }
        if token:
            self.headers["Authorization"] = f"Bearer {token}"

    def _request(self, method: str, path: str, **kwargs) -> httpx.Response:
        url = f"{self.base_url}{path}" if path.startswith("/") else path
        with httpx.Client(timeout=20.0, headers=self.headers) as client:
            return client.request(method, url, **kwargs)

    def list_user_repos(self, per_page: int = 50, page: int = 1) -> list[dict[str, Any]]:
        resp = self._request("GET", "/user/repos", params={"sort": "updated", "per_page": per_page, "page": page})
        resp.raise_for_status()
        return resp.json()

    def get_repo(self, full_name: str) -> dict[str, Any]:
        resp = self._request("GET", f"/repos/{full_name}")
        resp.raise_for_status()
        return resp.json()

    def list_branches(self, full_name: str) -> list[dict[str, Any]]:
        resp = self._request("GET", f"/repos/{full_name}/branches", params={"per_page": 100})
        resp.raise_for_status()
        return resp.json()

    def list_pull_requests(self, full_name: str, state: str = "all", per_page: int = 30) -> list[dict[str, Any]]:
        resp = self._request("GET", f"/repos/{full_name}/pulls", params={"state": state, "per_page": per_page})
        resp.raise_for_status()
        return resp.json()

    def get_pull_request(self, full_name: str, pr_number: int) -> dict[str, Any]:
        resp = self._request("GET", f"/repos/{full_name}/pulls/{pr_number}")
        resp.raise_for_status()
        return resp.json()

    def list_pr_commits(self, full_name: str, pr_number: int) -> list[dict[str, Any]]:
        resp = self._request("GET", f"/repos/{full_name}/pulls/{pr_number}/commits", params={"per_page": 100})
        resp.raise_for_status()
        return resp.json()

    def list_pr_files(self, full_name: str, pr_number: int) -> list[dict[str, Any]]:
        resp = self._request("GET", f"/repos/{full_name}/pulls/{pr_number}/files", params={"per_page": 100})
        resp.raise_for_status()
        return resp.json()

    def list_commits(self, full_name: str, per_page: int = 30) -> list[dict[str, Any]]:
        resp = self._request("GET", f"/repos/{full_name}/commits", params={"per_page": per_page})
        resp.raise_for_status()
        return resp.json()

    def get_repo_tree(self, full_name: str, branch: str = "main") -> list[dict[str, Any]]:
        resp = self._request("GET", f"/repos/{full_name}/git/trees/{branch}", params={"recursive": "1"})
        if resp.status_code != 200:
            return []
        return resp.json().get("tree", [])

    def get_file_content(self, full_name: str, path: str, ref: Optional[str] = None) -> Optional[str]:
        if "Authorization" not in self.headers and ref and self.base_url == "https://api.github.com":
            try:
                raw_url = f"https://raw.githubusercontent.com/{full_name}/{ref}/{path.lstrip('/')}"
                with httpx.Client(timeout=15.0, headers={"User-Agent": "DiffSentry-Bot/1.0"}) as client:
                    raw_resp = client.get(raw_url)
                    if raw_resp.status_code == 200:
                        return raw_resp.text
            except Exception:
                pass
        params = {"ref": ref} if ref else {}
        resp = self._request(
            "GET",
            f"/repos/{full_name}/contents/{path}",
            params=params,
            headers={**self.headers, "Accept": "application/vnd.github.raw+json"},
        )
        if resp.status_code != 200:
            return None
        return resp.text

    def create_pr_review(
        self,
        full_name: str,
        pr_number: int,
        commit_id: str,
        body: str,
        comments: list[dict[str, Any]],
        event: str = "COMMENT",
    ) -> Optional[dict[str, Any]]:
        payload: dict[str, Any] = {
            "commit_id": commit_id,
            "body": body,
            "event": event,
        }
        if comments:
            payload["comments"] = comments
        resp = self._request("POST", f"/repos/{full_name}/pulls/{pr_number}/reviews", json=payload)
        if resp.status_code in (200, 201):
            return resp.json()
        logger.warning("GitHub PR review post returned %s: %s", resp.status_code, resp.text[:300])
        return None

    def create_check_run(
        self,
        full_name: str,
        head_sha: str,
        name: str,
        conclusion: str,
        title: str,
        summary: str,
    ) -> Optional[dict[str, Any]]:
        payload = {
            "name": name,
            "head_sha": head_sha,
            "status": "completed",
            "conclusion": conclusion,
            "output": {"title": title, "summary": summary},
        }
        resp = self._request("POST", f"/repos/{full_name}/check-runs", json=payload)
        if resp.status_code in (200, 201):
            return resp.json()
        logger.info("GitHub check-run API returned %s (requires GitHub App token on some repos)", resp.status_code)
        return None
