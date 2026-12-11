from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.job import JobPosting


def search_active_jobs(
    db: Session,
    *,
    q: str | None = None,
    role: str | None = None,
    location: str | None = None,
    salary_min: int | None = None,
    experience_level: str | None = None,
    workplace_type: str | None = None,
    source_provider: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[JobPosting], int]:
    """Filter active (non-expired, deduplicated) job postings by candidate preferences."""
    query = db.query(JobPosting).filter(JobPosting.is_active.is_(True))

    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(
            or_(
                JobPosting.job_title.ilike(term),
                JobPosting.company.ilike(term),
                JobPosting.description.ilike(term),
                JobPosting.location.ilike(term),
            )
        )

    if role and role.strip():
        role_term = f"%{role.strip()}%"
        query = query.filter(
            or_(
                JobPosting.job_title.ilike(role_term),
                JobPosting.description.ilike(role_term),
            )
        )

    if location and location.strip():
        loc_term = f"%{location.strip()}%"
        query = query.filter(JobPosting.location.ilike(loc_term))

    if salary_min is not None:
        query = query.filter(
            or_(
                JobPosting.salary_max >= salary_min,
                JobPosting.salary_min >= salary_min,
            )
        )

    if experience_level and experience_level.strip():
        query = query.filter(JobPosting.experience_level == experience_level.strip().lower())

    if workplace_type and workplace_type.strip():
        query = query.filter(JobPosting.workplace_type == workplace_type.strip().lower())

    if source_provider and source_provider.strip():
        query = query.filter(JobPosting.source_provider == source_provider.strip().lower())

    total = query.count()
    items = (
        query.order_by(JobPosting.posting_date.desc(), JobPosting.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return items, total
