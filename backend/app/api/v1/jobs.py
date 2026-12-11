import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.job import JobPosting
from app.schemas.job import JobPostingResponse, JobSearchResponse
from app.services.job_search import search_active_jobs

router = APIRouter(prefix="/jobs", tags=["jobs"])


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


@router.get("/{job_id}", response_model=JobPostingResponse)
def get_job_detail(job_id: uuid.UUID, db: Session = Depends(get_db)):
    job = db.query(JobPosting).filter(JobPosting.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job posting not found")
    return JobPostingResponse.model_validate(job)
