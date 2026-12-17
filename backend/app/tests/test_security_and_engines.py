import numpy as np
from app.embeddings.indexer import cosine_similarity
from app.models.github import Repository
from app.security.scanner import build_cyclonedx_sbom, parse_dependencies_from_manifest, scan_files_security
from app.tests.conftest import register_and_auth


def test_cosine_similarity_handles_pgvector_numpy_arrays():
    a = [1.0, 0.0, 0.0]
    b = np.array([1.0, 0.0, 0.0], dtype=float)
    assert cosine_similarity(a, b) == 1.0
    assert cosine_similarity(a, None) == 0.0


def test_security_scanner_detects_secrets_and_owasp():
    vulnerable_code = (
        "import subprocess, hashlib\n"
        "AWS_KEY = 'AKIA1234567890ABCDEF'\n"
        "def run_cmd(user_cmd):\n"
        "    subprocess.run(user_cmd, shell=True)\n"
        "def weak_hash(pw):\n"
        "    return hashlib.md5(pw.encode()).hexdigest()\n"
    )
    findings = scan_files_security({"app/vulnerable.py": vulnerable_code})
    categories = {f.category for f in findings}
    assert any("AWS" in c or "Secret" in c for c in categories)
    assert any("Command Injection" in c or "subprocess" in c.lower() for c in categories)


def test_ast_indexing_semantic_search_test_gen_impact_and_analytics(client, db_session):
    data, headers = register_and_auth(client, "sec@diffsentry.dev", "Sec", "SecOrg")
    org_id = data["organizations"][0]["id"]

    repo = Repository(
        organization_id=org_id,
        name="core",
        full_name="secorg/core",
        owner_login="secorg",
        default_branch="main",
        is_active=True,
    )
    db_session.add(repo)
    db_session.commit()

    # 1. Incremental indexing
    files = {
        "app/payments.py": "def process_payment(amount, card_token):\n    if amount <= 0:\n        raise ValueError('invalid')\n    return {'paid': amount}\n",
        "app/routes.py": "from app.payments import process_payment\ndef checkout_endpoint(req):\n    return process_payment(req.amount, req.token)\n",
    }
    idx1 = client.post(f"/api/v1/repositories/{repo.id}/index", headers=headers, json={"files": files})
    assert idx1.status_code == 200
    assert idx1.json()["indexed_files"] == 2

    # Second run skips unchanged files
    idx2 = client.post(f"/api/v1/repositories/{repo.id}/index", headers=headers, json={"files": files})
    assert idx2.status_code == 200
    assert idx2.json()["skipped_files"] == 2

    # 2. Semantic search
    search = client.get(f"/api/v1/repositories/{repo.id}/search?q=process_payment", headers=headers)
    assert search.status_code == 200
    assert len(search.json()["results"]) >= 1

    # 3. Change impact graph
    impact = client.get(f"/api/v1/repositories/{repo.id}/impact?files=app/payments.py", headers=headers)
    assert impact.status_code == 200
    assert "app/routes.py" in impact.json()["impact_summary"]["affected_modules"]

    # 4. Security scan endpoint
    sec = client.post(
        "/api/v1/security/scan",
        headers=headers,
        json={"repository_id": repo.id, "files": {"app/unsafe.py": "import os\nos.system(input())\n"}},
    )
    assert sec.status_code == 201
    assert sec.json()["findings_count"] >= 1

    # 5. Test generation & safe verification
    tgen = client.post(
        "/api/v1/tests/generate",
        headers=headers,
        json={
            "repository_id": repo.id,
            "target_file": "app/payments.py",
            "source_code": files["app/payments.py"],
            "test_type": "unit",
        },
    )
    assert tgen.status_code == 201
    test_id = tgen.json()["id"]

    exec_resp = client.post(f"/api/v1/tests/{test_id}/execute", headers=headers)
    assert exec_resp.status_code == 200
    assert exec_resp.json()["execution_status"] in ("syntax_verified", "passed")

    # 6. Team analytics, AI observability & audit logs
    team = client.get("/api/v1/analytics/team", headers=headers)
    assert team.status_code == 200
    assert team.json()["kpis"]["connected_repositories"] == 1

    ai_obs = client.get("/api/v1/analytics/ai-usage", headers=headers)
    assert ai_obs.status_code == 200

    audits = client.get("/api/v1/analytics/audit-logs", headers=headers)
    assert audits.status_code == 200
    assert len(audits.json()["items"]) >= 1

    # 7. SBOM generation
    deps = parse_dependencies_from_manifest("requirements.txt", "fastapi==0.115.11\nrequests==2.32.3\n")
    sbom = build_cyclonedx_sbom("secorg/core", deps)
    assert sbom["bomFormat"] == "CycloneDX"
    assert len(sbom["components"]) == 2
