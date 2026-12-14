import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models.admin import AuditLog
from app.models.orchestration import AIAgentExecution

# Per-1K token blended pricing in USD for cost estimation
_MODEL_PRICING_PER_1K: dict[str, tuple[float, float]] = {
    "gpt-4o-mini": (0.00015, 0.00060),
    "claude-3-5-sonnet-latest": (0.00300, 0.01500),
    "gemini-2.0-flash": (0.00010, 0.00040),
    "careerpilot-v1": (0.00005, 0.00015),
}


def estimate_token_cost_usd(
    model_name: str,
    prompt_tokens: int,
    completion_tokens: int,
) -> float:
    in_rate, out_rate = _MODEL_PRICING_PER_1K.get(model_name, (0.00010, 0.00030))
    cost = (prompt_tokens / 1000.0) * in_rate + (completion_tokens / 1000.0) * out_rate
    return round(cost, 6)


def record_audit_log(
    db: Session,
    *,
    user_id: uuid.UUID | None,
    action: str,
    resource_type: str,
    resource_id: uuid.UUID | None = None,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    """Persist an immutable audit log entry for security and admin observability."""
    entry = AuditLog(
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details,
    )
    db.add(entry)
    return entry


def record_agent_execution(
    db: Session,
    *,
    user_id: uuid.UUID | None,
    agent_name: str,
    action_type: str,
    resource_type: str,
    resource_id: uuid.UUID | None = None,
    workflow_execution_id: uuid.UUID | None = None,
    provider_name: str = "deterministic",
    model_name: str = "careerpilot-v1",
    status: str = "completed",
    attempt_number: int = 1,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    latency_ms: int = 0,
    estimated_cost_usd: float | None = None,
    error_message: str | None = None,
) -> AIAgentExecution:
    """Append an immutable AI agent execution record and corresponding audit log."""
    total_tokens = max(0, prompt_tokens) + max(0, completion_tokens)
    cost = (
        estimated_cost_usd
        if estimated_cost_usd is not None
        else estimate_token_cost_usd(model_name, prompt_tokens, completion_tokens)
    )
    execution = AIAgentExecution(
        user_id=user_id,
        workflow_execution_id=workflow_execution_id,
        agent_name=agent_name,
        action_type=action_type,
        resource_type=resource_type,
        resource_id=resource_id,
        provider_name=provider_name,
        model_name=model_name,
        status=status,
        attempt_number=attempt_number,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
        latency_ms=max(0, latency_ms),
        estimated_cost_usd=cost,
        error_message=error_message,
    )
    db.add(execution)
    db.flush()

    record_audit_log(
        db,
        user_id=user_id,
        action=f"agent.{agent_name}.{action_type}",
        resource_type=resource_type,
        resource_id=resource_id or execution.id,
        details={
            "agent_execution_id": str(execution.id),
            "workflow_execution_id": str(workflow_execution_id) if workflow_execution_id else None,
            "provider_name": provider_name,
            "model_name": model_name,
            "status": status,
            "attempt_number": attempt_number,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
            "latency_ms": max(0, latency_ms),
            "estimated_cost_usd": cost,
            "error_message": error_message,
        },
    )
    return execution
