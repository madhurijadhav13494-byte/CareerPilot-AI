import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.application import ApplicationStatus


class ApplicationFormAnswerItem(BaseModel):
    key: str = Field(min_length=1, max_length=64)
    question: str = Field(min_length=1, max_length=512)
    answer: str = ""
    source: str = Field(default="verified_profile", max_length=64)
    needs_review: bool = False


class ApplicationActivityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    application_id: uuid.UUID
    user_id: uuid.UUID
    activity_type: str
    from_status: str | None = None
    to_status: str | None = None
    summary: str
    details: dict | None = None
    created_at: datetime


class JobSummaryForApplication(BaseModel):
    id: uuid.UUID
    job_title: str
    company: str
    location: str
    workplace_type: str
    experience_level: str
    source_provider: str
    original_application_url: str


class JobApplicationCreateRequest(BaseModel):
    job_posting_id: uuid.UUID
    status: ApplicationStatus = ApplicationStatus.SAVED
    tailored_resume_id: uuid.UUID | None = None
    deadline_at: datetime | None = None
    interview_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=4000)


class JobApplicationStatusUpdateRequest(BaseModel):
    status: ApplicationStatus
    note: str | None = Field(default=None, max_length=1000)
    deadline_at: datetime | None = None
    interview_at: datetime | None = None


class ApplicationPrepareRequest(BaseModel):
    tailored_resume_id: uuid.UUID | None = None


class ApplicationAssistantUpdateRequest(BaseModel):
    cover_letter_text: str = Field(min_length=1, max_length=12000)
    form_answers: list[ApplicationFormAnswerItem] = Field(default_factory=list)
    approve_review: bool = False
    notes: str | None = Field(default=None, max_length=4000)


class ApplicationNoteRequest(BaseModel):
    summary: str = Field(min_length=1, max_length=512)
    details: dict | None = None


class JobApplicationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    job_posting_id: uuid.UUID
    tailored_resume_id: uuid.UUID | None = None
    status: str
    cover_letter_text: str | None = None
    form_answers: list[ApplicationFormAnswerItem] = Field(default_factory=list)
    review_status: str
    reviewed_at: datetime | None = None
    applied_at: datetime | None = None
    deadline_at: datetime | None = None
    interview_at: datetime | None = None
    notes: str | None = None
    created_at: datetime
    updated_at: datetime
    job: JobSummaryForApplication | None = None
    activity_count: int = 0


class JobApplicationDetailResponse(JobApplicationResponse):
    activities: list[ApplicationActivityResponse] = Field(default_factory=list)


class JobApplicationListResponse(BaseModel):
    items: list[JobApplicationResponse]
    total: int
    statuses: list[str]
