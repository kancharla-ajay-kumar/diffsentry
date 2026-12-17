import hashlib
import hmac
import json

from app.models.github import Repository
from app.tests.conftest import register_and_auth


def _sign(body: bytes, secret: str) -> str:
    return "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


def test_github_webhook_signature_and_deduplication(client, db_session):
    data, _ = register_and_auth(client, "hook@diffsentry.dev", "Hook User", "HookOrg")
    org_id = data["organizations"][0]["id"]

    repo = Repository(
        organization_id=org_id,
        name="demo-repo",
        full_name="acme/demo-repo",
        owner_login="acme",
        default_branch="main",
        is_active=True,
    )
    db_session.add(repo)
    db_session.commit()

    payload = {
        "action": "opened",
        "repository": {"full_name": "acme/demo-repo"},
        "pull_request": {
            "id": 1001,
            "number": 42,
            "title": "Fix auth token check",
            "body": "Validates JWT expiry.",
            "state": "open",
            "user": {"login": "dev1"},
            "base": {"ref": "main", "sha": "base123"},
            "head": {"ref": "fix/jwt", "sha": "head456"},
            "additions": 10,
            "deletions": 2,
            "changed_files": 1,
        },
    }
    raw = json.dumps(payload).encode("utf-8")

    # Reject invalid signature
    bad = client.post(
        "/api/v1/webhooks/github",
        content=raw,
        headers={
            "X-GitHub-Event": "pull_request",
            "X-GitHub-Delivery": "deliv-001",
            "X-Hub-Signature-256": "sha256=deadbeef",
        },
    )
    assert bad.status_code == 401

    # Accept valid signature
    ok = client.post(
        "/api/v1/webhooks/github",
        content=raw,
        headers={
            "X-GitHub-Event": "pull_request",
            "X-GitHub-Delivery": "deliv-001",
            "X-Hub-Signature-256": _sign(raw, "test-webhook-secret-12345"),
        },
    )
    assert ok.status_code == 202
    assert ok.json()["status"] == "queued_review"

    # Deduplicate identical delivery id
    dup = client.post(
        "/api/v1/webhooks/github",
        content=raw,
        headers={
            "X-GitHub-Event": "pull_request",
            "X-GitHub-Delivery": "deliv-001",
            "X-Hub-Signature-256": _sign(raw, "test-webhook-secret-12345"),
        },
    )
    assert dup.status_code == 202
    assert dup.json()["status"] == "duplicate_ignored"
