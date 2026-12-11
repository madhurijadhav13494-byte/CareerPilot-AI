import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.user import AccountStatus, UserRole


class AdminUserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str | None = None
    role: str
    account_status: str
    is_email_verified: bool
    created_at: datetime


class AdminUserUpdate(BaseModel):
    role: UserRole | None = None
    account_status: AccountStatus | None = None


class AIProviderConfigBase(BaseModel):
    provider_name: str = Field(min_length=1, max_length=64)
    model_name: str = Field(min_length=1, max_length=128)
    is_enabled: bool = True
    is_default: bool = False
    priority: int = Field(default=1, ge=1, le=100)


class AIProviderConfigUpdate(BaseModel):
    model_name: str | None = Field(default=None, min_length=1, max_length=128)
    is_enabled: bool | None = None
    is_default: bool | None = None
    priority: int | None = Field(default=None, ge=1, le=100)


class AIProviderConfigResponse(AIProviderConfigBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    updated_at: datetime


class JobProviderConfigBase(BaseModel):
    provider_name: str = Field(min_length=1, max_length=64)
    base_url: str = Field(min_length=1, max_length=512)
    is_enabled: bool = True
    sync_interval_minutes: int = Field(default=60, ge=5, le=10080)


class JobProviderConfigUpdate(BaseModel):
    base_url: str | None = Field(default=None, min_length=1, max_length=512)
    is_enabled: bool | None = None
    sync_interval_minutes: int | None = Field(default=None, ge=5, le=10080)


class JobProviderConfigResponse(JobProviderConfigBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    updated_at: datetime


class SystemConfigUpdate(BaseModel):
    value: dict[str, Any]
    description: str | None = None


class SystemConfigResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    key: str
    value: dict[str, Any]
    description: str | None = None
    updated_at: datetime


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID | None = None
    action: str
    resource_type: str
    resource_id: uuid.UUID | None = None
    details: dict[str, Any] | None = None
    created_at: datetime
