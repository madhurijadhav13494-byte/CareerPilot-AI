import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

WorkflowType = Literal["job_match_and_tailor", "full_application_prep", "outreach_workflow"]
ExternalActionType = Literal["email_dispatch", "application_submission"]


class JobMatchingAgentOutput(BaseModel):
    job_id: uuid.UUID
    job_title: str
    company_name: str
    overall_score: int = Field(ge=0, le=100)
    matched_skills: list[str]
    partially_matched_skills: list[str]
    missing_skills: list[str]


class ResumeTailoringAgentOutput(BaseModel):
    tailored_resume_id: uuid.UUID
    template_id: str
    validation_passed: bool
    matched_keywords: list[str]


class ApplicationPrepAgentOutput(BaseModel):
    application_id: uuid.UUID
    cover_letter_length: int = Field(ge=1)
    form_answers_count: int = Field(ge=1)
    needs_approval: bool = True


class WorkflowStepRecord(BaseModel):
    step_name: str
    agent_name: str
    status: str
    attempts: int = 1
    timeout_seconds: int = 30
    latency_ms: int = 0
    schema_validated: bool = True
    output_summary: dict[str, Any] | None = None
    error: str | None = None
    started_at: datetime
    completed_at: datetime | None = None


class WorkflowTriggerRequest(BaseModel):
    workflow_type: WorkflowType = "job_match_and_tailor"
    job_posting_id: uuid.UUID | None = None
    template_id: str = "modern_minimal"
    timeout_seconds: int = Field(default=30, ge=1, le=300)
    max_retries: int = Field(default=2, ge=0, le=5)
    prepare_approval_gate: bool = True
    external_action_type: ExternalActionType = "application_submission"


class WorkflowExecutionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    workflow_type: str
    status: str
    current_step: str | None = None
    steps: list[dict[str, Any]]
    input_payload: dict[str, Any]
    output_payload: dict[str, Any] | None = None
    error_message: str | None = None
    timeout_seconds: int
    max_retries: int
    retry_count: int
    started_at: datetime
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ApprovalRequestCreate(BaseModel):
    action_type: ExternalActionType
    resource_type: str = Field(min_length=1, max_length=64)
    resource_id: uuid.UUID | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    workflow_execution_id: uuid.UUID | None = None


class ApprovalDecisionRequest(BaseModel):
    approved: bool
    confirmation_text: str | None = None
    signature: str | None = None
    note: str | None = None


class ExternalActionExecutionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    approval_request_id: uuid.UUID
    user_id: uuid.UUID
    action_type: str
    resource_type: str
    resource_id: uuid.UUID | None = None
    status: str
    execution_result: dict[str, Any] | None = None
    error_message: str | None = None
    executed_at: datetime
    created_at: datetime


class ApprovalRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    workflow_execution_id: uuid.UUID | None = None
    action_type: str
    resource_type: str
    resource_id: uuid.UUID | None = None
    payload: dict[str, Any]
    payload_hash: str
    status: str
    decision_method: str | None = None
    candidate_signature: str | None = None
    decision_note: str | None = None
    decided_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    external_execution: ExternalActionExecutionResponse | None = None


class AIAgentExecutionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID | None = None
    workflow_execution_id: uuid.UUID | None = None
    agent_name: str
    action_type: str
    resource_type: str
    resource_id: uuid.UUID | None = None
    provider_name: str
    model_name: str
    status: str
    attempt_number: int
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    latency_ms: int
    estimated_cost_usd: float
    error_message: str | None = None
    created_at: datetime


class AgentExecutionSummaryResponse(BaseModel):
    total_executions: int
    total_tokens: int
    total_cost_usd: float
    avg_latency_ms: float
    items: list[AIAgentExecutionResponse]
