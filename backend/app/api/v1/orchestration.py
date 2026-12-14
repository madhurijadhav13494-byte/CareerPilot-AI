import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.orchestration import (
    AIAgentExecution,
    ApprovalRequest,
    ExternalActionExecution,
    WorkflowExecution,
)
from app.models.profile import CandidateProfile
from app.models.user import User
from app.schemas.orchestration import (
    AgentExecutionSummaryResponse,
    AIAgentExecutionResponse,
    ApprovalDecisionRequest,
    ApprovalRequestCreate,
    ApprovalRequestResponse,
    ExternalActionExecutionResponse,
    WorkflowExecutionResponse,
    WorkflowTriggerRequest,
)
from app.services.approval_gate import (
    create_approval_request,
    decide_approval_request,
    sign_approval_payload,
)
from app.services.orchestrator import execute_career_workflow

router = APIRouter(prefix="/orchestration", tags=["orchestration"])


def _enrich_approval(db: Session, approval: ApprovalRequest) -> ApprovalRequestResponse:
    ext = (
        db.query(ExternalActionExecution)
        .filter(ExternalActionExecution.approval_request_id == approval.id)
        .first()
    )
    resp = ApprovalRequestResponse.model_validate(approval)
    if ext:
        resp.external_execution = ExternalActionExecutionResponse.model_validate(ext)
    return resp


@router.post(
    "/workflows",
    response_model=WorkflowExecutionResponse,
    status_code=status.HTTP_201_CREATED,
)
def trigger_workflow(
    payload: WorkflowTriggerRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == current_user.id).first()
    try:
        workflow = execute_career_workflow(
            db,
            user=current_user,
            profile=profile,
            req=payload,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    db.commit()
    db.refresh(workflow)
    return WorkflowExecutionResponse.model_validate(workflow)


@router.get("/workflows", response_model=list[WorkflowExecutionResponse])
def list_workflows(
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(WorkflowExecution)
        .filter(WorkflowExecution.user_id == current_user.id)
        .order_by(WorkflowExecution.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [WorkflowExecutionResponse.model_validate(r) for r in rows]


@router.get("/workflows/{workflow_id}", response_model=WorkflowExecutionResponse)
def get_workflow(
    workflow_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = (
        db.query(WorkflowExecution)
        .filter(
            WorkflowExecution.id == workflow_id,
            WorkflowExecution.user_id == current_user.id,
        )
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workflow not found")
    return WorkflowExecutionResponse.model_validate(row)


@router.post(
    "/approvals",
    response_model=ApprovalRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
def request_approval(
    payload: ApprovalRequestCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    approval = create_approval_request(
        db,
        user_id=current_user.id,
        action_type=payload.action_type,
        resource_type=payload.resource_type,
        resource_id=payload.resource_id,
        payload=payload.payload,
        workflow_execution_id=payload.workflow_execution_id,
    )
    db.commit()
    db.refresh(approval)
    return _enrich_approval(db, approval)


@router.get("/approvals", response_model=list[ApprovalRequestResponse])
def list_approvals(
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(ApprovalRequest)
        .filter(ApprovalRequest.user_id == current_user.id)
        .order_by(ApprovalRequest.created_at.desc())
        .limit(limit)
        .all()
    )
    return [_enrich_approval(db, r) for r in rows]


@router.get("/approvals/{approval_id}/signature-challenge")
def get_signature_challenge(
    approval_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    approval = (
        db.query(ApprovalRequest)
        .filter(
            ApprovalRequest.id == approval_id,
            ApprovalRequest.user_id == current_user.id,
        )
        .first()
    )
    if not approval:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Approval request not found"
        )
    return {
        "approval_id": str(approval.id),
        "payload_hash": approval.payload_hash,
        "signature": sign_approval_payload(current_user.id, approval.payload_hash),
    }


@router.post("/approvals/{approval_id}/decide", response_model=ApprovalRequestResponse)
def decide_approval(
    approval_id: uuid.UUID,
    payload: ApprovalDecisionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    approval = (
        db.query(ApprovalRequest)
        .filter(
            ApprovalRequest.id == approval_id,
            ApprovalRequest.user_id == current_user.id,
        )
        .first()
    )
    if not approval:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Approval request not found"
        )

    try:
        decide_approval_request(
            db,
            approval=approval,
            user_id=current_user.id,
            approved=payload.approved,
            confirmation_text=payload.confirmation_text,
            signature=payload.signature,
            note=payload.note,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

    db.commit()
    db.refresh(approval)
    return _enrich_approval(db, approval)


@router.get("/external-actions", response_model=list[ExternalActionExecutionResponse])
def list_external_actions(
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(ExternalActionExecution)
        .filter(ExternalActionExecution.user_id == current_user.id)
        .order_by(ExternalActionExecution.executed_at.desc())
        .limit(limit)
        .all()
    )
    return [ExternalActionExecutionResponse.model_validate(r) for r in rows]


@router.get("/executions", response_model=AgentExecutionSummaryResponse)
def list_my_agent_executions(
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(AIAgentExecution)
        .filter(AIAgentExecution.user_id == current_user.id)
        .order_by(AIAgentExecution.created_at.desc())
        .limit(limit)
        .all()
    )
    total_tokens = sum(r.total_tokens for r in rows)
    total_cost = round(sum(r.estimated_cost_usd for r in rows), 6)
    avg_latency = round(sum(r.latency_ms for r in rows) / len(rows), 2) if rows else 0.0
    return AgentExecutionSummaryResponse(
        total_executions=len(rows),
        total_tokens=total_tokens,
        total_cost_usd=total_cost,
        avg_latency_ms=avg_latency,
        items=[AIAgentExecutionResponse.model_validate(r) for r in rows],
    )
