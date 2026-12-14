import time
import uuid

from pydantic import BaseModel

from app.core.config import get_settings
from app.models.admin import AuditLog
from app.models.orchestration import (
    AIAgentExecution,
    ApprovalRequest,
    ExternalActionExecution,
    WorkflowExecution,
)
from app.services.approval_gate import execute_external_action, sign_approval_payload
from app.services.orchestrator import run_step_with_policy


def _register_candidate(client, email: str) -> dict:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
            "full_name": "Orchestrator Candidate",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _login_admin(client) -> str:
    settings = get_settings()
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": settings.SEED_ADMIN_EMAIL, "password": settings.SEED_ADMIN_PASSWORD},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def test_workflow_orchestration_and_approval_gate_flow(client, db_session):
    reg = _register_candidate(client, "orch.flow@example.com")
    headers = {"Authorization": f"Bearer {reg['access_token']}"}
    user_id = uuid.UUID(reg["user"]["id"])

    # Trigger full application prep workflow with approval gate
    wf_resp = client.post(
        "/api/v1/orchestration/workflows",
        headers=headers,
        json={
            "workflow_type": "full_application_prep",
            "prepare_approval_gate": True,
            "external_action_type": "application_submission",
        },
    )
    assert wf_resp.status_code == 201, wf_resp.text
    wf_data = wf_resp.json()
    assert wf_data["status"] == "awaiting_approval"
    assert len(wf_data["steps"]) == 3
    assert all(s["schema_validated"] is True for s in wf_data["steps"])

    approval_id = wf_data["output_payload"]["approval_request_id"]

    # External action must NOT be executed yet while approval is pending
    ext_before = client.get("/api/v1/orchestration/external-actions", headers=headers)
    assert ext_before.status_code == 200
    assert len(ext_before.json()) == 0

    # Invalid cryptographic signature must be rejected
    bad_sig_resp = client.post(
        f"/api/v1/orchestration/approvals/{approval_id}/decide",
        headers=headers,
        json={"approved": True, "signature": "invalid-signature"},
    )
    assert bad_sig_resp.status_code == 400

    # Fetch signature challenge and approve with valid cryptographic signature
    challenge = client.get(
        f"/api/v1/orchestration/approvals/{approval_id}/signature-challenge",
        headers=headers,
    )
    assert challenge.status_code == 200
    sig = challenge.json()["signature"]
    payload_hash = challenge.json()["payload_hash"]
    assert sig == sign_approval_payload(user_id, payload_hash)

    decide_resp = client.post(
        f"/api/v1/orchestration/approvals/{approval_id}/decide",
        headers=headers,
        json={"approved": True, "signature": sig, "note": "Signed by candidate"},
    )
    assert decide_resp.status_code == 200, decide_resp.text
    decided = decide_resp.json()
    assert decided["status"] == "approved"
    assert decided["decision_method"] == "cryptographic_signature"
    assert decided["external_execution"] is not None
    assert decided["external_execution"]["status"] == "executed"

    # Workflow should now be completed
    wf_after = client.get(f"/api/v1/orchestration/workflows/{wf_data['id']}", headers=headers)
    assert wf_after.status_code == 200
    assert wf_after.json()["status"] == "completed"

    # Audit logs and AI agent executions should be populated
    exec_resp = client.get("/api/v1/orchestration/executions", headers=headers)
    assert exec_resp.status_code == 200
    exec_summary = exec_resp.json()
    assert exec_summary["total_executions"] >= 4
    assert exec_summary["total_tokens"] > 0
    assert exec_summary["total_cost_usd"] > 0

    audit_rows = db_session.query(AuditLog).filter(AuditLog.user_id == user_id).all()
    assert len(audit_rows) >= 5

    # Admin can inspect platform-wide agent executions, workflows, and approvals
    admin_token = _login_admin(client)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    admin_execs = client.get("/api/v1/admin/agent-executions", headers=admin_headers)
    assert admin_execs.status_code == 200
    assert admin_execs.json()["total_executions"] >= 4

    # Candidate cannot access admin agent-executions
    forbidden = client.get("/api/v1/admin/agent-executions", headers=headers)
    assert forbidden.status_code == 403


def test_approval_rejection_blocks_external_execution(client, db_session):
    reg = _register_candidate(client, "orch.reject@example.com")
    headers = {"Authorization": f"Bearer {reg['access_token']}"}

    ap_resp = client.post(
        "/api/v1/orchestration/approvals",
        headers=headers,
        json={
            "action_type": "email_dispatch",
            "resource_type": "outreach_email_draft",
            "payload": {"recipient": "recruiter@example.com", "subject": "Hello"},
        },
    )
    assert ap_resp.status_code == 201
    ap_id = ap_resp.json()["id"]

    rej_resp = client.post(
        f"/api/v1/orchestration/approvals/{ap_id}/decide",
        headers=headers,
        json={"approved": False, "note": "Do not send"},
    )
    assert rej_resp.status_code == 200
    assert rej_resp.json()["status"] == "rejected"
    assert rej_resp.json()["external_execution"] is None

    # Attempting to call execute_external_action directly on a rejected request raises ValueError
    approval_row = (
        db_session.query(ApprovalRequest)
        .filter(ApprovalRequest.id == uuid.UUID(ap_id))
        .first()
    )
    try:
        execute_external_action(db_session, approval=approval_row)
        raise AssertionError("Expected ValueError when executing unapproved request")
    except ValueError:
        pass

    assert db_session.query(ExternalActionExecution).count() == 0


def test_orchestrator_retry_and_timeout_and_schema_validation(client, db_session):
    reg = _register_candidate(client, "orch.retry@example.com")
    user_id = uuid.UUID(reg["user"]["id"])

    wf = WorkflowExecution(
        user_id=user_id,
        workflow_type="job_match_and_tailor",
        status="running",
        steps=[],
        input_payload={},
        timeout_seconds=1,
        max_retries=2,
        retry_count=0,
    )
    db_session.add(wf)
    db_session.flush()

    class SampleSchema(BaseModel):
        score: int

    attempts = {"count": 0}

    def flaky_step():
        attempts["count"] += 1
        if attempts["count"] == 1:
            # First attempt fails Pydantic schema validation (missing required field)
            return {"wrong_field": 1}, None, 50, 10
        return {"score": 92}, None, 60, 20

    validated, step_record = run_step_with_policy(
        db_session,
        workflow=wf,
        step_name="flaky_test_step",
        agent_name="test_agent",
        action_type="validate_schema",
        resource_type="test_resource",
        output_schema=SampleSchema,
        fn=flaky_step,
        timeout_seconds=2,
        max_retries=2,
    )
    assert validated.score == 92
    assert step_record["attempts"] == 2
    assert wf.retry_count == 1

    # Verify timeout policy triggers retry and eventual failure
    def slow_step():
        time.sleep(1.5)
        return {"score": 50}, None, 10, 10

    try:
        run_step_with_policy(
            db_session,
            workflow=wf,
            step_name="timeout_test_step",
            agent_name="timeout_agent",
            action_type="slow_op",
            resource_type="test_resource",
            output_schema=SampleSchema,
            fn=slow_step,
            timeout_seconds=1,
            max_retries=0,
        )
        raise AssertionError("Expected RuntimeError on timeout")
    except RuntimeError as exc:
        assert "timed out" in str(exc)

    failed_execs = (
        db_session.query(AIAgentExecution)
        .filter(
            AIAgentExecution.workflow_execution_id == wf.id,
            AIAgentExecution.status == "failed",
        )
        .all()
    )
    assert len(failed_execs) == 1
