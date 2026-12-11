import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class NormalizedJobData(BaseModel):
    external_id: str
    source_provider: str
    job_title: str
    company: str
    location: str = "Remote"
    workplace_type: str = "remote"
    experience_level: str = "mid"
    salary_min: int | None = None
    salary_max: int | None = None
    salary_currency: str = "USD"
    description: str
    requirements: list[str] = Field(default_factory=list)
    posting_date: datetime
    expires_at: datetime | None = None
    original_application_url: str
    is_expired_in_source: bool = False
    raw_payload: dict[str, Any] | None = None


class JobPostingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    external_id: str
    source_provider: str
    dedup_key: str
    job_title: str
    company: str
    location: str
    workplace_type: str
    experience_level: str
    salary_min: int | None
    salary_max: int | None
    salary_currency: str
    description: str
    requirements: list[str]
    posting_date: datetime
    expires_at: datetime | None
    original_application_url: str
    is_active: bool
    last_seen_at: datetime
    created_at: datetime
    updated_at: datetime


class JobSearchResponse(BaseModel):
    items: list[JobPostingResponse]
    total: int
    limit: int
    offset: int


class JobIngestionRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    provider_name: str
    status: str
    fetched_count: int
    created_count: int
    deduplicated_count: int
    expired_count: int
    error_message: str | None
    started_at: datetime
    completed_at: datetime | None


class JobIngestRequest(BaseModel):
    providers: list[str] | None = None
    authorized_feed_items: list[dict[str, Any]] | None = None


class JobIngestSummaryResponse(BaseModel):
    runs: list[JobIngestionRunResponse]
    total_fetched: int
    total_created: int
    total_deduplicated: int
    total_expired: int


class CompatibilityFactorBreakdown(BaseModel):
    factor: Literal[
        "technical_skills",
        "professional_experience",
        "education_requirements",
        "location_preferences",
    ]
    label: str
    weight: float
    score: int
    weighted_score: float
    status: Literal["matched", "partial", "gap", "not_provided"]
    explanation: str


class SkillMatchDetail(BaseModel):
    skill: str
    status: Literal["matched", "partial", "unmentioned"]
    evidence: str | None = None


class JobCompatibilityResponse(BaseModel):
    job_id: uuid.UUID
    job_title: str
    company: str
    overall_score: int
    match_tier: Literal["strong", "good", "moderate", "low"]
    summary: str
    factors: list[CompatibilityFactorBreakdown]
    matched_skills: list[str]
    partially_matched_skills: list[str]
    unmentioned_competencies: list[str]
    skill_details: list[SkillMatchDetail]
    unpopulated_profile_fields: list[str]
    evaluated_at: datetime


class JobMatchItem(BaseModel):
    job: JobPostingResponse
    compatibility: JobCompatibilityResponse


class JobMatchListResponse(BaseModel):
    items: list[JobMatchItem]
    total: int
    limit: int
    offset: int
