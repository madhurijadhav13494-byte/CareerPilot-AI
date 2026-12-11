import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class ResumeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    filename: str
    content_type: str
    file_size_bytes: int
    storage_key: str
    status: str
    parser_method: str | None = None
    parsed_data: dict[str, Any] | None = None
    ats_score: int | None = None
    ats_report: dict[str, Any] | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime


class ATSReportResponse(BaseModel):
    resume_id: uuid.UUID
    filename: str
    status: str
    ats_score: int | None = None
    ats_report: dict[str, Any] | None = None


class ResumeTemplateInfo(BaseModel):
    id: str
    name: str
    description: str
    section_order: list[str]
    accent: str


class TailorResumeRequest(BaseModel):
    job_posting_id: uuid.UUID
    template_id: str = "classic_ats"
    proposed_overrides: dict[str, Any] | None = None


class ValidateDraftRequest(BaseModel):
    draft: dict[str, Any]


class ValidationReportSchema(BaseModel):
    passed: bool
    checked_items: int
    rejected_claims: list[dict[str, str]]
    warnings: list[str]
    verified_entities: dict[str, int]


class TailoredResumeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    job_posting_id: uuid.UUID
    template_id: str
    status: str
    baseline_snapshot: dict[str, Any]
    tailored_content: dict[str, Any]
    validation_report: dict[str, Any]
    diff_summary: dict[str, Any]
    pdf_storage_key: str | None = None
    docx_storage_key: str | None = None
    pdf_size_bytes: int | None = None
    docx_size_bytes: int | None = None
    created_at: datetime
    updated_at: datetime


class TailoredResumeCompareResponse(BaseModel):
    tailored_resume_id: uuid.UUID
    job_posting_id: uuid.UUID
    template_id: str
    baseline_snapshot: dict[str, Any]
    tailored_content: dict[str, Any]
    diff_summary: dict[str, Any]
    validation_report: dict[str, Any]
