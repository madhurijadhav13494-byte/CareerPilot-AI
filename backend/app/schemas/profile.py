import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.profile import WorkplacePreference


class EmploymentItem(BaseModel):
    company: str = Field(min_length=1, max_length=255)
    title: str = Field(min_length=1, max_length=255)
    location: str | None = Field(default=None, max_length=255)
    start_date: str = Field(min_length=1, max_length=32)
    end_date: str | None = Field(default=None, max_length=32)
    is_current: bool = False
    description: str | None = Field(default=None, max_length=4000)


class EducationItem(BaseModel):
    institution: str = Field(min_length=1, max_length=255)
    degree: str = Field(min_length=1, max_length=255)
    field_of_study: str | None = Field(default=None, max_length=255)
    start_year: int | None = Field(default=None, ge=1950, le=2100)
    end_year: int | None = Field(default=None, ge=1950, le=2100)
    grade: str | None = Field(default=None, max_length=64)


class CertificationItem(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    issuer: str | None = Field(default=None, max_length=255)
    issued_date: str | None = Field(default=None, max_length=32)
    credential_url: str | None = Field(default=None, max_length=512)


class ProjectItem(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    url: str | None = Field(default=None, max_length=512)
    technologies: list[str] = Field(default_factory=list)


class CandidateProfileUpdate(BaseModel):
    # Contact & identity details
    full_name: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=64)
    location: str | None = Field(default=None, max_length=255)
    linkedin_url: str | None = Field(default=None, max_length=512)
    portfolio_url: str | None = Field(default=None, max_length=512)
    avatar_url: str | None = Field(default=None, max_length=512)

    # Career overview
    experience_level: str | None = Field(default=None, max_length=64)
    current_job_title: str | None = Field(default=None, max_length=255)
    summary: str | None = Field(default=None, max_length=5000)

    # Structured career lists
    target_roles: list[str] = Field(default_factory=list)
    employment_history: list[EmploymentItem] = Field(default_factory=list)
    education: list[EducationItem] = Field(default_factory=list)
    technical_skills: list[str] = Field(default_factory=list)
    soft_skills: list[str] = Field(default_factory=list)
    certifications: list[CertificationItem] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)

    # Compensation & preferences
    expected_salary_min: int | None = Field(default=None, ge=0)
    expected_salary_max: int | None = Field(default=None, ge=0)
    salary_currency: str = Field(default="USD", min_length=3, max_length=10)
    notice_period_days: int | None = Field(default=None, ge=0, le=365)
    workplace_preference: WorkplacePreference = WorkplacePreference.REMOTE

    @model_validator(mode="after")
    def validate_salary_range(self) -> "CandidateProfileUpdate":
        if (
            self.expected_salary_min is not None
            and self.expected_salary_max is not None
            and self.expected_salary_max < self.expected_salary_min
        ):
            raise ValueError(
                "expected_salary_max must be greater than or equal to expected_salary_min"
            )
        return self


class CandidateProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    full_name: str | None = None
    phone: str | None = None
    location: str | None = None
    linkedin_url: str | None = None
    portfolio_url: str | None = None
    avatar_url: str | None = None
    experience_level: str | None = None
    current_job_title: str | None = None
    summary: str | None = None
    target_roles: list[str]
    employment_history: list[EmploymentItem]
    education: list[EducationItem]
    technical_skills: list[str]
    soft_skills: list[str]
    certifications: list[CertificationItem]
    projects: list[ProjectItem]
    expected_salary_min: int | None = None
    expected_salary_max: int | None = None
    salary_currency: str
    notice_period_days: int | None = None
    workplace_preference: str
    created_at: datetime
    updated_at: datetime
