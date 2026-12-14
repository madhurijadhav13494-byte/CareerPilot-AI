import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    event_type: str
    title: str
    message: str
    is_read: bool
    read_at: datetime | None = None
    email_sent: bool
    email_sent_at: datetime | None = None
    related_entity_type: str | None = None
    related_entity_id: uuid.UUID | None = None
    payload: dict | None = None
    created_at: datetime


class NotificationListResponse(BaseModel):
    items: list[NotificationResponse]
    total: int
    unread_count: int


class AutomationPreferenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID
    in_app_enabled: bool
    email_enabled: bool
    job_match_min_score: int
    deadline_reminder_hours: int
    interview_reminder_hours: int
    follow_up_business_days: int
    updated_at: datetime


class AutomationPreferenceUpdateRequest(BaseModel):
    in_app_enabled: bool | None = None
    email_enabled: bool | None = None
    job_match_min_score: int | None = Field(default=None, ge=0, le=100)
    deadline_reminder_hours: int | None = Field(default=None, ge=1, le=336)
    interview_reminder_hours: int | None = Field(default=None, ge=1, le=168)
    follow_up_business_days: int | None = Field(default=None, ge=1, le=30)


class AutomationEvaluateResponse(BaseModel):
    job_match_notifications: int
    deadline_notifications: int
    interview_notifications: int
    follow_up_drafts_created: int
    follow_up_notifications: int
    total_notifications_created: int
