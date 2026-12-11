from app.core.config import get_settings


def _register_candidate(client, email: str = "candidate.rbac@example.com") -> str:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "CandidatePass123!",
            "confirm_password": "CandidatePass123!",
            "full_name": "RBAC Candidate",
        },
    )
    assert resp.status_code == 201
    return resp.json()["access_token"]


def _login_admin(client) -> str:
    settings = get_settings()
    resp = client.post(
        "/api/v1/auth/login",
        json={
            "email": settings.SEED_ADMIN_EMAIL,
            "password": settings.SEED_ADMIN_PASSWORD,
        },
    )
    assert resp.status_code == 200
    return resp.json()["access_token"]


def test_candidate_receives_403_on_admin_endpoints(client):
    token = _register_candidate(client)
    headers = {"Authorization": f"Bearer {token}"}

    for path in (
        "/api/v1/admin/users",
        "/api/v1/admin/providers/ai",
        "/api/v1/admin/providers/jobs",
        "/api/v1/admin/configs",
        "/api/v1/admin/audit-logs",
    ):
        resp = client.get(path, headers=headers)
        assert resp.status_code == 403, f"Expected 403 for {path}, got {resp.status_code}"


def test_platform_admin_can_manage_providers_configs_users_and_audit_logs(client):
    candidate_token = _register_candidate(client, "managed.user@example.com")
    assert candidate_token

    admin_token = _login_admin(client)
    headers = {"Authorization": f"Bearer {admin_token}"}

    # AI providers
    ai_list = client.get("/api/v1/admin/providers/ai", headers=headers)
    assert ai_list.status_code == 200
    providers = ai_list.json()
    assert len(providers) >= 1
    provider_id = providers[0]["id"]

    ai_update = client.put(
        f"/api/v1/admin/providers/ai/{provider_id}",
        json={"model_name": "gpt-4o", "is_enabled": True},
        headers=headers,
    )
    assert ai_update.status_code == 200
    assert ai_update.json()["model_name"] == "gpt-4o"

    # Job providers
    job_list = client.get("/api/v1/admin/providers/jobs", headers=headers)
    assert job_list.status_code == 200
    job_id = job_list.json()[0]["id"]

    job_update = client.put(
        f"/api/v1/admin/providers/jobs/{job_id}",
        json={"sync_interval_minutes": 30},
        headers=headers,
    )
    assert job_update.status_code == 200
    assert job_update.json()["sync_interval_minutes"] == 30

    # System configs
    cfg_put = client.put(
        "/api/v1/admin/configs/feature.flags",
        json={"value": {"mock_interviews": True}, "description": "Feature toggles"},
        headers=headers,
    )
    assert cfg_put.status_code == 200
    assert cfg_put.json()["value"]["mock_interviews"] is True

    # Users list
    users_resp = client.get("/api/v1/admin/users", headers=headers)
    assert users_resp.status_code == 200
    assert any(u["email"] == "managed.user@example.com" for u in users_resp.json())

    # Audit logs
    logs_resp = client.get("/api/v1/admin/audit-logs", headers=headers)
    assert logs_resp.status_code == 200
    actions = {entry["action"] for entry in logs_resp.json()}
    assert "admin.ai_provider.update" in actions
    assert "admin.job_provider.update" in actions
    assert "admin.system_config.upsert" in actions
