import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RecruiterDiscoverRequest(BaseModel):
    company: str | None = Field(default=None, max_length=255)
    job_posting_id: uuid.UUID | None = None


class RecruiterContactResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company: str
    job_posting_id: uuid.UUID | None
    full_name: str
    designation: str
    department: str
    public_email: str | None
    profile_url: str
    source_directory: str
    is_verified: bool
    verified_at: datetime
    created_at: datetime


class GmailStatusResponse(BaseModel):
    connected: bool
    email: str | None = None
    scopes: list[str] = Field(default_factory=list)
    connected_at: datetime | None = None


class GmailConnectUrlResponse(BaseModel):
    authorization_url: str
    redirect_uri: str
    scopes: list[str]
    configured: bool


class GmailConnectRequest(BaseModel):
    code: str = Field(min_length=1)
    redirect_uri: str | None = None


class EmailDraftCreateRequest(BaseModel):
    recruiter_id: uuid.UUID | None = None
    job_posting_id: uuid.UUID | None = None
    tailored_resume_id: uuid.UUID | None = None
    recipient_email: EmailStr | None = None
    recipient_name: str | None = Field(default=None, max_length=255)
    subject: str | None = Field(default=None, max_length=512)
    body_text: str | None = None
    attachment_format: Literal["pdf", "docx"] = "pdf"


class EmailDraftUpdateRequest(BaseModel):
    recipient_email: EmailStr | None = None
    recipient_name: str | None = Field(default=None, max_length=255)
    subject: str | None = Field(default=None, max_length=512)
    body_text: str | None = None
    tailored_resume_id: uuid.UUID | None = None
    attachment_format: Literal["pdf", "docx"] | None = None


class EmailDraftApproveRequest(BaseModel):
    approved: bool = True


class OutreachEmailDraftResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    recruiter_id: uuid.UUID | None
    job_posting_id: uuid.UUID | None
    tailored_resume_id: uuid.UUID | None
    recipient_email: str
    recipient_name: str | None
    subject: str
    body_text: str
    attachment_format: str
    status: str
    is_follow_up: bool = False
    parent_draft_id: uuid.UUID | None = None
    gmail_message_id: str | None
    gmail_thread_id: str | None = None
    approved_at: datetime | None
    sent_at: datetime | None
    reply_detected_at: datetime | None = None
    follow_up_generated_at: datetime | None = None
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class LinkedInGenerateRequest(BaseModel):
    recruiter_id: uuid.UUID
    job_posting_id: uuid.UUID | None = None


class LinkedInOutreachDraftResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    recruiter_id: uuid.UUID | None
    job_posting_id: uuid.UUID | None
    connection_note: str
    follow_up_message: str
    connection_note_length: int
    follow_up_length: int
    copied_count: int
    created_at: datetime
    updated_at: datetime
