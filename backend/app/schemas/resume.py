from datetime import datetime
from typing import Any
import uuid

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
