import hashlib
import hmac
import json
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.application import ApplicationActivity, JobApplication
from app.models.orchestration import ApprovalRequest, ExternalActionExecution, WorkflowExecution
from app.services.audit import record_agent_execution, record_audit_log


def compute_payload_hash(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def sign_approval_payload(user_id: uuid.UUID, payload_hash: str) -> str:
    """Compute an HMAC-SHA256 candidate cryptographic signature for an approval payload."""
    secret = get_settings().JWT_SECRET_KEY.encode("utf-8")
    message = f"{user_id}:{payload_hash}".encode("utf-8")
    return hmac.new(secret, message, hashlib.sha256).hexdigest()


def verify_approval_signature(user_id: uuid.UUID, payload_hash: str, signature: str) -> bool:
    expected = sign_approval_payload(user_id, payload_hash)
    return hmac.compare_digest(expected, signature.strip())


def create_approval_request(
    db: Session,
    *,
    user_id: uuid.UUID,
    action_type: str,
    resource_type: str,
    resource_id: uuid.UUID | None,
    payload: dict[str, Any],
    workflow_execution_id: uuid.UUID | None = None,
) -> ApprovalRequest:
    """Create a pending approval gate record and halt any linked workflow."""
    payload_hash = compute_payload_hash(payload)
    approval = ApprovalRequest(
        user_id=user_id,
        workflow_execution_id=workflow_execution_id,
        action_type=action_type,
        resource_type=resource_type,
        resource_id=resource_id,
        payload=payload,
        payload_hash=payload_hash,
        status="pending",
    )
    db.add(approval)
    db.flush()

    if workflow_execution_id is not None:
        wf = (
            db.query(WorkflowExecution)
            .filter(WorkflowExecution.id == workflow_execution_id)
            .first()
        )
        if wf:
            wf.status = "awaiting_approval"
            wf.current_step = "approval_gate"

    record_audit_log(
        db,
        user_id=user_id,
        action="approval_gate.requested",
        resource_type=resource_type,
        resource_id=approval.id,
        details={
            "approval_request_id": str(approval.id),
            "action_type": action_type,
            "payload_hash": payload_hash,
            "workflow_execution_id": str(workflow_execution_id) if workflow_execution_id else None,
        },
    )
    return approval


def execute_external_action(
    db: Session,
    *,
    approval: ApprovalRequest,
) -> ExternalActionExecution:
    """Execute a gated external action ONLY after explicit approval."""
    if approval.status != "approved":
        raise ValueError("External action cannot execute without an approved ApprovalRequest")

    existing = (
        db.query(ExternalActionExecution)
        .filter(ExternalActionExecution.approval_request_id == approval.id)
        .first()
    )
    if existing:
        return existing

    now = datetime.now(timezone.utc)
    result_data: dict[str, Any] = {
        "action_type": approval.action_type,
        "resource_type": approval.resource_type,
        "resource_id": str(approval.resource_id) if approval.resource_id else None,
        "payload_hash": approval.payload_hash,
        "dispatched_at": now.isoformat(),
    }

    if approval.action_type == "application_submission" and approval.resource_id:
        app_row = (
            db.query(JobApplication)
            .filter(
                JobApplication.id == approval.resource_id,
                JobApplication.user_id == approval.user_id,
            )
            .first()
        )
        if app_row:
            prev_status = app_row.status
            app_row.status = "Applied"
            app_row.review_status = "approved"
            app_row.applied_at = now
            db.add(
                ApplicationActivity(
                    application_id=app_row.id,
                    user_id=approval.user_id,
                    activity_type="external_action_dispatched",
                    from_status=prev_status,
                    to_status="Applied",
                    summary="Dispatched after candidate approval gate confirmation",
                )
            )
            result_data["application_status"] = "Applied"

    execution = ExternalActionExecution(
        approval_request_id=approval.id,
        user_id=approval.user_id,
        action_type=approval.action_type,
        resource_type=approval.resource_type,
        resource_id=approval.resource_id,
        status="executed",
        execution_result=result_data,
        executed_at=now,
    )
    db.add(execution)
    db.flush()

    record_audit_log(
        db,
        user_id=approval.user_id,
        action=f"external_action.{approval.action_type}.executed",
        resource_type=approval.resource_type,
        resource_id=execution.id,
        details={
            "approval_request_id": str(approval.id),
            "external_action_execution_id": str(execution.id),
            "payload_hash": approval.payload_hash,
        },
    )
    return execution


def decide_approval_request(
    db: Session,
    *,
    approval: ApprovalRequest,
    user_id: uuid.UUID,
    approved: bool,
    confirmation_text: str | None = None,
    signature: str | None = None,
    note: str | None = None,
) -> tuple[ApprovalRequest, ExternalActionExecution | None]:
    """Process a candidate's explicit approval or rejection decision."""
    if approval.user_id != user_id:
        raise PermissionError("Not authorized to decide this approval request")
    if approval.status != "pending":
        raise ValueError(f"Approval request is already '{approval.status}'")

    now = datetime.now(timezone.utc)
    external_exec: ExternalActionExecution | None = None

    if approved:
        if signature:
            if not verify_approval_signature(user_id, approval.payload_hash, signature):
                raise ValueError("Invalid cryptographic signature for approval payload")
            decision_method = "cryptographic_signature"
            stored_signature = signature.strip()
        else:
            if confirmation_text is not None and confirmation_text.strip().upper() not in {
                "CONFIRM",
                "APPROVE",
                "YES",
            }:
                raise ValueError("Confirmation text must be CONFIRM, APPROVE, or YES")
            decision_method = "explicit_confirmation"
            stored_signature = sign_approval_payload(user_id, approval.payload_hash)

        approval.status = "approved"
        approval.decision_method = decision_method
        approval.candidate_signature = stored_signature
        approval.decision_note = note
        approval.decided_at = now

        record_agent_execution(
            db,
            user_id=user_id,
            workflow_execution_id=approval.workflow_execution_id,
            agent_name="approval_gate",
            action_type="approval_approved",
            resource_type="approval_request",
            resource_id=approval.id,
            prompt_tokens=24,
            completion_tokens=12,
            latency_ms=8,
        )

        external_exec = execute_external_action(db, approval=approval)

        if approval.workflow_execution_id:
            wf = (
                db.query(WorkflowExecution)
                .filter(WorkflowExecution.id == approval.workflow_execution_id)
                .first()
            )
            if wf:
                wf.status = "completed"
                wf.current_step = "completed"
                wf.completed_at = now
                out = dict(wf.output_payload or {})
                out["external_action_execution_id"] = str(external_exec.id)
                wf.output_payload = out
    else:
        approval.status = "rejected"
        approval.decision_method = "explicit_rejection"
        approval.decision_note = note
        approval.decided_at = now

        record_agent_execution(
            db,
            user_id=user_id,
            workflow_execution_id=approval.workflow_execution_id,
            agent_name="approval_gate",
            action_type="approval_rejected",
            resource_type="approval_request",
            resource_id=approval.id,
            prompt_tokens=20,
            completion_tokens=10,
            latency_ms=5,
        )

        if approval.workflow_execution_id:
            wf = (
                db.query(WorkflowExecution)
                .filter(WorkflowExecution.id == approval.workflow_execution_id)
                .first()
            )
            if wf:
                wf.status = "rejected"
                wf.current_step = "approval_gate"
                wf.completed_at = now

    return approval, external_exec
