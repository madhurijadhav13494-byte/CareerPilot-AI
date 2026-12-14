import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.database import get_db
from app.models.admin import AIProviderConfig, AuditLog, JobProviderConfig, SystemConfig
from app.models.job import JobIngestionRun
from app.models.orchestration import AIAgentExecution, ApprovalRequest, WorkflowExecution
from app.models.user import User
from app.schemas.admin import (
    AdminUserResponse,
    AdminUserUpdate,
    AIProviderConfigBase,
    AIProviderConfigResponse,
    AIProviderConfigUpdate,
    AuditLogResponse,
    JobProviderConfigBase,
    JobProviderConfigResponse,
    JobProviderConfigUpdate,
    SystemConfigResponse,
    SystemConfigUpdate,
)
from app.schemas.job import (
    JobIngestionRunResponse,
    JobIngestRequest,
    JobIngestSummaryResponse,
)
from app.schemas.orchestration import (
    AgentExecutionSummaryResponse,
    AIAgentExecutionResponse,
    ApprovalRequestResponse,
    WorkflowExecutionResponse,
)
from app.services.audit import record_audit_log
from app.services.job_ingestion import run_ingestion_pipeline

router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
)


@router.get("/users", response_model=list[AdminUserResponse])
def list_users(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    users = db.query(User).order_by(User.created_at.desc()).offset(offset).limit(limit).all()
    return [AdminUserResponse.model_validate(u) for u in users]


@router.patch("/users/{user_id}", response_model=AdminUserResponse)
def update_user(
    user_id: uuid.UUID,
    payload: AdminUserUpdate,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if payload.role is not None:
        user.role = payload.role.value
    if payload.account_status is not None:
        user.account_status = payload.account_status.value

    record_audit_log(
        db,
        user_id=admin_user.id,
        action="admin.user.update",
        resource_type="user",
        resource_id=user.id,
        details=payload.model_dump(mode="json", exclude_none=True),
    )
    db.commit()
    db.refresh(user)
    return AdminUserResponse.model_validate(user)


@router.get("/providers/ai", response_model=list[AIProviderConfigResponse])
def list_ai_providers(db: Session = Depends(get_db)):
    providers = db.query(AIProviderConfig).order_by(AIProviderConfig.priority.asc()).all()
    return [AIProviderConfigResponse.model_validate(p) for p in providers]


@router.post(
    "/providers/ai",
    response_model=AIProviderConfigResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_ai_provider(
    payload: AIProviderConfigBase,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(AIProviderConfig)
        .filter(AIProviderConfig.provider_name == payload.provider_name)
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="AI provider already configured",
        )
    provider = AIProviderConfig(**payload.model_dump())
    db.add(provider)
    db.flush()
    record_audit_log(
        db,
        user_id=admin_user.id,
        action="admin.ai_provider.create",
        resource_type="ai_provider_config",
        resource_id=provider.id,
        details=payload.model_dump(),
    )
    db.commit()
    db.refresh(provider)
    return AIProviderConfigResponse.model_validate(provider)


@router.put("/providers/ai/{provider_id}", response_model=AIProviderConfigResponse)
def update_ai_provider(
    provider_id: uuid.UUID,
    payload: AIProviderConfigUpdate,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    provider = db.query(AIProviderConfig).filter(AIProviderConfig.id == provider_id).first()
    if not provider:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI provider not found")

    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(provider, field, value)

    record_audit_log(
        db,
        user_id=admin_user.id,
        action="admin.ai_provider.update",
        resource_type="ai_provider_config",
        resource_id=provider.id,
        details=payload.model_dump(exclude_none=True),
    )
    db.commit()
    db.refresh(provider)
    return AIProviderConfigResponse.model_validate(provider)


@router.get("/providers/jobs", response_model=list[JobProviderConfigResponse])
def list_job_providers(db: Session = Depends(get_db)):
    providers = db.query(JobProviderConfig).order_by(JobProviderConfig.provider_name.asc()).all()
    return [JobProviderConfigResponse.model_validate(p) for p in providers]


@router.post(
    "/providers/jobs",
    response_model=JobProviderConfigResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_job_provider(
    payload: JobProviderConfigBase,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(JobProviderConfig)
        .filter(JobProviderConfig.provider_name == payload.provider_name)
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Job provider already configured",
        )
    provider = JobProviderConfig(**payload.model_dump())
    db.add(provider)
    db.flush()
    record_audit_log(
        db,
        user_id=admin_user.id,
        action="admin.job_provider.create",
        resource_type="job_provider_config",
        resource_id=provider.id,
        details=payload.model_dump(),
    )
    db.commit()
    db.refresh(provider)
    return JobProviderConfigResponse.model_validate(provider)


@router.put("/providers/jobs/{provider_id}", response_model=JobProviderConfigResponse)
def update_job_provider(
    provider_id: uuid.UUID,
    payload: JobProviderConfigUpdate,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    provider = db.query(JobProviderConfig).filter(JobProviderConfig.id == provider_id).first()
    if not provider:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job provider not found")

    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(provider, field, value)

    record_audit_log(
        db,
        user_id=admin_user.id,
        action="admin.job_provider.update",
        resource_type="job_provider_config",
        resource_id=provider.id,
        details=payload.model_dump(exclude_none=True),
    )
    db.commit()
    db.refresh(provider)
    return JobProviderConfigResponse.model_validate(provider)


@router.get("/configs", response_model=list[SystemConfigResponse])
def list_system_configs(db: Session = Depends(get_db)):
    configs = db.query(SystemConfig).order_by(SystemConfig.key.asc()).all()
    return [SystemConfigResponse.model_validate(c) for c in configs]


@router.put("/configs/{key}", response_model=SystemConfigResponse)
def upsert_system_config(
    key: str,
    payload: SystemConfigUpdate,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    config = db.query(SystemConfig).filter(SystemConfig.key == key).first()
    if config:
        config.value = payload.value
        if payload.description is not None:
            config.description = payload.description
    else:
        config = SystemConfig(key=key, value=payload.value, description=payload.description)
        db.add(config)
        db.flush()

    record_audit_log(
        db,
        user_id=admin_user.id,
        action="admin.system_config.upsert",
        resource_type="system_config",
        resource_id=config.id,
        details={"key": key},
    )
    db.commit()
    db.refresh(config)
    return SystemConfigResponse.model_validate(config)


@router.get("/audit-logs", response_model=list[AuditLogResponse])
def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).offset(offset).limit(limit).all()
    return [AuditLogResponse.model_validate(entry) for entry in logs]


@router.post("/jobs/ingest", response_model=JobIngestSummaryResponse)
def trigger_job_ingestion(
    payload: JobIngestRequest | None = None,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    req = payload or JobIngestRequest()
    runs = run_ingestion_pipeline(
        db,
        providers=req.providers,
        authorized_feed_items=req.authorized_feed_items,
    )
    record_audit_log(
        db,
        user_id=admin_user.id,
        action="admin.jobs.ingest",
        resource_type="job_ingestion",
        details={
            "providers": req.providers or "all_enabled",
            "runs": len(runs),
            "created": sum(r.created_count for r in runs),
            "deduplicated": sum(r.deduplicated_count for r in runs),
            "expired": sum(r.expired_count for r in runs),
        },
    )
    db.commit()
    return JobIngestSummaryResponse(
        runs=[JobIngestionRunResponse.model_validate(r) for r in runs],
        total_fetched=sum(r.fetched_count for r in runs),
        total_created=sum(r.created_count for r in runs),
        total_deduplicated=sum(r.deduplicated_count for r in runs),
        total_expired=sum(r.expired_count for r in runs),
    )


@router.get("/jobs/ingestion-runs", response_model=list[JobIngestionRunResponse])
def list_job_ingestion_runs(
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
):
    runs = (
        db.query(JobIngestionRun)
        .order_by(JobIngestionRun.started_at.desc())
        .limit(limit)
        .all()
    )
    return [JobIngestionRunResponse.model_validate(r) for r in runs]


@router.get("/agent-executions", response_model=AgentExecutionSummaryResponse)
def list_platform_agent_executions(
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(AIAgentExecution)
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


@router.get("/workflows", response_model=list[WorkflowExecutionResponse])
def list_platform_workflows(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(WorkflowExecution)
        .order_by(WorkflowExecution.created_at.desc())
        .limit(limit)
        .all()
    )
    return [WorkflowExecutionResponse.model_validate(r) for r in rows]


@router.get("/approvals", response_model=list[ApprovalRequestResponse])
def list_platform_approvals(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(ApprovalRequest)
        .order_by(ApprovalRequest.created_at.desc())
        .limit(limit)
        .all()
    )
    return [ApprovalRequestResponse.model_validate(r) for r in rows]
