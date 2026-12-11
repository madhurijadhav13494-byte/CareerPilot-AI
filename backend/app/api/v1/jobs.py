import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.job import JobPosting
from app.models.profile import CandidateProfile
from app.models.user import User
from app.schemas.job import (
    JobCompatibilityResponse,
    JobMatchItem,
    JobMatchListResponse,
    JobPostingResponse,
    JobSearchResponse,
)
from app.services.job_matching import evaluate_job_compatibility
from app.services.job_search import search_active_jobs

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _get_profile_or_empty(db: Session, user: User) -> CandidateProfile:
    profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    if profile is not None:
        return profile
    return CandidateProfile(
        user_id=user.id,
        target_roles=[],
        employment_history=[],
        education=[],
        technical_skills=[],
        soft_skills=[],
        certifications=[],
        projects=[],
        workplace_preference="remote",
    )


@router.get("", response_model=JobSearchResponse)
def list_jobs(
    q: str | None = Query(
        default=None, description="Keyword search across title, company, description"
    ),
    role: str | None = Query(default=None, description="Filter by role or job title"),
    location: str | None = Query(default=None, description="Filter by location"),
    salary_min: int | None = Query(default=None, ge=0, description="Minimum salary filter"),
    experience_level: str | None = Query(
        default=None, description="Experience level: entry, mid, senior, lead"
    ),
    workplace_type: str | None = Query(
        default=None, description="Workplace preference: remote, hybrid, onsite"
    ),
    source_provider: str | None = Query(
        default=None, description="Source provider: adzuna, greenhouse, lever, authorized_feed"
    ),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    items, total = search_active_jobs(
        db,
        q=q,
        role=role,
        location=location,
        salary_min=salary_min,
        experience_level=experience_level,
        workplace_type=workplace_type,
        source_provider=source_provider,
        limit=limit,
        offset=offset,
    )
    return JobSearchResponse(
        items=[JobPostingResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/matches", response_model=JobMatchListResponse)
def list_job_matches(
    q: str | None = Query(
        default=None, description="Keyword search across title, company, description"
    ),
    role: str | None = Query(default=None, description="Filter by role or job title"),
    location: str | None = Query(default=None, description="Filter by location"),
    salary_min: int | None = Query(default=None, ge=0, description="Minimum salary filter"),
    experience_level: str | None = Query(
        default=None, description="Experience level: entry, mid, senior, lead"
    ),
    workplace_type: str | None = Query(
        default=None, description="Workplace preference: remote, hybrid, onsite"
    ),
    source_provider: str | None = Query(
        default=None, description="Source provider: adzuna, greenhouse, lever, authorized_feed"
    ),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_profile_or_empty(db, current_user)
    all_items, total = search_active_jobs(
        db,
        q=q,
        role=role,
        location=location,
        salary_min=salary_min,
        experience_level=experience_level,
        workplace_type=workplace_type,
        source_provider=source_provider,
        limit=200,
        offset=0,
    )
    scored = [
        JobMatchItem(
            job=JobPostingResponse.model_validate(job),
            compatibility=evaluate_job_compatibility(profile, job),
        )
        for job in all_items
    ]
    scored.sort(key=lambda item: item.compatibility.overall_score, reverse=True)
    paged = scored[offset : offset + limit]
    return JobMatchListResponse(items=paged, total=total, limit=limit, offset=offset)


@router.get("/{job_id}", response_model=JobPostingResponse)
def get_job_detail(job_id: uuid.UUID, db: Session = Depends(get_db)):
    job = db.query(JobPosting).filter(JobPosting.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job posting not found")
    return JobPostingResponse.model_validate(job)


@router.get("/{job_id}/compatibility", response_model=JobCompatibilityResponse)
def get_job_compatibility(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = (
        db.query(JobPosting)
        .filter(JobPosting.id == job_id, JobPosting.is_active.is_(True))
        .first()
    )
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active job posting not found",
        )
    profile = _get_profile_or_empty(db, current_user)
    return evaluate_job_compatibility(profile, job)
