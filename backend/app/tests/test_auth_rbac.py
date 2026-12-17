from app.tests.conftest import register_and_auth


def test_health_and_readiness(client):
    h = client.get("/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"

    r = client.get("/ready")
    assert r.status_code == 200
    assert r.json()["database"] == "connected"


def test_registration_login_profile_and_logout(client):
    data, headers = register_and_auth(client, "owner@diffsentry.dev", "Alice Owner", "Security Lab")
    assert data["user"]["email"] == "owner@diffsentry.dev"
    assert data["organizations"][0]["role"] == "owner"

    # Login
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@diffsentry.dev", "password": "StrongPassword!123"},
    )
    assert login_resp.status_code == 200
    assert "access_token" in login_resp.json()

    # Bad password
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@diffsentry.dev", "password": "wrong"},
    )
    assert bad_login.status_code == 401

    # Profile update
    patch_resp = client.patch(
        "/api/v1/auth/me",
        headers=headers,
        json={"full_name": "Alice Principal", "preferences_json": {"theme": "light"}},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["full_name"] == "Alice Principal"

    # Logout
    logout_resp = client.post("/api/v1/auth/logout")
    assert logout_resp.status_code == 200


def test_rbac_and_organization_isolation(client):
    _, owner_headers = register_and_auth(client, "alice@org1.dev", "Alice", "Org One")
    viewer_data, viewer_headers = register_and_auth(client, "bob@org2.dev", "Bob", "Org Two")

    # Add Bob as a viewer in Org One
    add_resp = client.post(
        "/api/v1/organizations/members",
        headers=owner_headers,
        json={"email": "bob@org2.dev", "role": "viewer"},
    )
    assert add_resp.status_code == 201
    bob_in_org1_headers = {
        "Authorization": f"Bearer {viewer_data['access_token']}",
        "X-Organization-ID": owner_headers["X-Organization-ID"],
    }

    # Viewer cannot create a team (requires admin+)
    denied = client.post(
        "/api/v1/organizations/teams",
        headers=bob_in_org1_headers,
        json={"name": "Platform"},
    )
    assert denied.status_code == 403

    # Owner can create team
    ok = client.post(
        "/api/v1/organizations/teams",
        headers=owner_headers,
        json={"name": "Platform"},
    )
    assert ok.status_code == 201

    # Cross-org isolation: Eve from Org Three cannot access Org One
    eve_data, _ = register_and_auth(client, "eve@org3.dev", "Eve", "Org Three")
    cross = client.get(
        "/api/v1/organizations/current",
        headers={
            "Authorization": f"Bearer {eve_data['access_token']}",
            "X-Organization-ID": owner_headers["X-Organization-ID"],
        },
    )
    assert cross.status_code == 403
