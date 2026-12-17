from unittest.mock import patch

from app.core.redis_client import get_redis_client
from app.models.github import ChangedFile, PullRequest, Repository
from app.tests.conftest import register_and_auth


def test_redis_disconnection_gracefully_falls_back():
    with patch("app.core.redis_client.redis.Redis.from_url", side_effect=ConnectionError("Redis offline")):
        client = get_redis_client()
        client.set("test_key", "ok")
        assert client.get("test_key") == "ok"


def test_llm_provider_failure_degrades_gracefully_to_static_analysis(client, db_session):
    data, headers = register_and_auth(client, "fail@diffsentry.dev", "FailTest", "FailOrg")
    org_id = data["organizations"][0]["id"]

    repo = Repository(
        organization_id=org_id,
        name="fail-repo",
        full_name="failorg/fail-repo",
        owner_login="failorg",
        default_branch="main",
        is_active=True,
    )
    db_session.add(repo)
    db_session.flush()

    pr = PullRequest(
        organization_id=org_id,
        repository_id=repo.id,
        number=11,
        title="Unsafe eval change",
        state="open",
        author_login="dev",
        base_branch="main",
        head_branch="feat/eval",
    )
    db_session.add(pr)
    db_session.flush()

    db_session.add(
        ChangedFile(
            organization_id=org_id,
            pull_request_id=pr.id,
            filename="app/runner.py",
            status="modified",
            patch="@@ -1,1 +1,2 @@\n def run(x):\n+    return eval(x)\n",
        )
    )
    db_session.commit()

    failed_llm = {
        "ok": False,
        "error": "Groq rate limit exceeded",
        "model_used": "llama-3.3-70b-versatile",
        "input_tokens": 0,
        "output_tokens": 0,
        "latency_ms": 120,
        "retry_count": 2,
        "estimated_cost_usd": 0.0,
        "data": None,
    }
    with patch("app.ai.llm_provider.LLMClient.complete_json", return_value=failed_llm):
        resp = client.post(
            f"/api/v1/pull-requests/{pr.id}/reviews",
            headers=headers,
            json={"async_mode": False},
        )
    assert resp.status_code == 201
    assert resp.json()["status"] == "completed"
    assert resp.json()["total_findings"] >= 1

    ai_obs = client.get("/api/v1/analytics/ai-usage", headers=headers).json()
    assert len(ai_obs["recent_calls"]) >= 1
    assert ai_obs["recent_calls"][0]["success"] is False
