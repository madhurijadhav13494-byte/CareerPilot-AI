import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.application import (
    APPLICATION_STATUS_ORDER,
    ApplicationActivity,
    ApplicationReviewStatus,
    ApplicationStatus,
    JobApplication,
)
from app.models.job import JobPosting
from app.models.profile import CandidateProfile
from app.models.tailored_resume import TailoredResume
from app.models.user import User
from app.schemas.application import (
    ApplicationActivityResponse,
    ApplicationAssistantUpdateRequest,
    ApplicationNoteRequest,
    ApplicationPrepareRequest,
    JobApplicationCreateRequest,
    JobApplicationDetailResponse,
    JobApplicationListResponse,
    JobApplicationResponse,
    JobApplicationStatusUpdateRequest,
    JobSummaryForApplication,
)
from app.services.application_assistant import generate_cover_letter_and_answers
from app.services.audit import record_audit_log

router = APIRouter(prefix="/applications", tags=["applications"])


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _get_application_or_404(
    db: Session, application_id: uuid.UUID, user: User
) -> JobApplication:
    app_row = (
        db.query(JobApplication)
        .filter(JobApplication.id == application_id, JobApplication.user_id == user.id)
        .first()
    )
    if not app_row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job application not found",
        )
    return app_row


def _record_activity(
    db: Session,
    *,
    application_id: uuid.UUID,
    user_id: uuid.UUID,
    activity_type: str,
    summary: str,
    from_status: str | None = None,
    to_status: str | None = None,
    details: dict | None = None,
) -> ApplicationActivity:
    activity = ApplicationActivity(
        application_id=application_id,
        user_id=user_id,
        activity_type=activity_type,
        from_status=from_status,
        to_status=to_status,
        summary=summary,
        details=details,
    )
    db.add(activity)
    return activity


def _to_job_summary(job: JobPosting | None) -> JobSummaryForApplication | None:
    if not job:
        return None
    return JobSummaryForApplication(
        id=job.id,
        job_title=job.job_title,
        company=job.company,
        location=job.location,
        workplace_type=job.workplace_type,
        experience_level=job.experience_level,
        source_provider=job.source_provider,
        original_application_url=job.original_application_url,
    )


def _serialize_application(
    db: Session,
    app_row: JobApplication,
    job: JobPosting | None = None,
    activity_count: int | None = None,
) -> JobApplicationResponse:
    if job is None:
        job = db.query(JobPosting).filter(JobPosting.id == app_row.job_posting_id).first()
    if activity_count is None:
        activity_count = (
            db.query(ApplicationActivity)
            .filter(ApplicationActivity.application_id == app_row.id)
            .count()
        )
    base = JobApplicationResponse.model_validate(app_row)
    return base.model_copy(
        update={
            "job": _to_job_summary(job),
            "activity_count": activity_count,
        }
    )


@router.get("", response_model=JobApplicationListResponse)
def list_applications(
    status_filter: str | None = Query(default=None, alias="status"),
    q: str | None = Query(default=None, description="Search by job title or company"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(JobApplication).filter(JobApplication.user_id == current_user.id)
    if status_filter:
        query = query.filter(JobApplication.status == status_filter)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.join(JobPosting, JobPosting.id == JobApplication.job_posting_id).filter(
            or_(JobPosting.job_title.ilike(term), JobPosting.company.ilike(term))
        )

    rows = query.order_by(JobApplication.updated_at.desc()).all()

    job_ids = {r.job_posting_id for r in rows}
    jobs_by_id: dict[uuid.UUID, JobPosting] = {}
    if job_ids:
        for j in db.query(JobPosting).filter(JobPosting.id.in_(job_ids)).all():
            jobs_by_id[j.id] = j

    app_ids = [r.id for r in rows]
    counts_by_app: dict[uuid.UUID, int] = {}
    if app_ids:
        for act in (
            db.query(ApplicationActivity.application_id)
            .filter(ApplicationActivity.application_id.in_(app_ids))
            .all()
        ):
            counts_by_app[act[0]] = counts_by_app.get(act[0], 0) + 1

    items = [
        _serialize_application(
            db,
            r,
            job=jobs_by_id.get(r.job_posting_id),
            activity_count=counts_by_app.get(r.id, 0),
        )
        for r in rows
    ]
    return JobApplicationListResponse(
        items=items,
        total=len(items),
        statuses=APPLICATION_STATUS_ORDER,
    )


@router.post("", response_model=JobApplicationResponse, status_code=status.HTTP_201_CREATED)
def create_application(
    payload: JobApplicationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(JobPosting).filter(JobPosting.id == payload.job_posting_id).first()
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Job posting not found"
        )

    existing = (
        db.query(JobApplication)
        .filter(
            JobApplication.user_id == current_user.id,
            JobApplication.job_posting_id == payload.job_posting_id,
        )
        .first()
    )
    if existing:
        return _serialize_application(db, existing, job=job)

    if payload.tailored_resume_id:
        resume = (
            db.query(TailoredResume)
            .filter(
                TailoredResume.id == payload.tailored_resume_id,
                TailoredResume.user_id == current_user.id,
            )
            .first()
        )
        if not resume:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Tailored resume not found"
            )

    applied_at = _utc_now() if payload.status == ApplicationStatus.APPLIED else None
    app_row = JobApplication(
        user_id=current_user.id,
        job_posting_id=job.id,
        tailored_resume_id=payload.tailored_resume_id,
        status=payload.status.value,
        form_answers=[],
        review_status=ApplicationReviewStatus.NOT_PREPARED.value,
        applied_at=applied_at,
        deadline_at=payload.deadline_at,
        interview_at=payload.interview_at,
        notes=payload.notes,
    )
    db.add(app_row)
    db.flush()

    _record_activity(
        db,
        application_id=app_row.id,
        user_id=current_user.id,
        activity_type="created",
        to_status=app_row.status,
        summary=f"Tracked {job.job_title} at {job.company} in status '{app_row.status}'",
        details={
            "source_provider": job.source_provider,
            "source_url": job.original_application_url,
        },
    )
    record_audit_log(
        db,
        user_id=current_user.id,
        action="application.created",
        resource_type="job_application",
        resource_id=app_row.id,
        details={"job_posting_id": str(job.id), "status": app_row.status},
    )
    db.commit()
    db.refresh(app_row)
    return _serialize_application(db, app_row, job=job, activity_count=1)


@router.get("/{application_id}", response_model=JobApplicationDetailResponse)
def get_application_detail(
    application_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    app_row = _get_application_or_404(db, application_id, current_user)
    activities = (
        db.query(ApplicationActivity)
        .filter(ApplicationActivity.application_id == app_row.id)
        .order_by(ApplicationActivity.created_at.desc())
        .all()
    )
    base = _serialize_application(db, app_row, activity_count=len(activities))
    return JobApplicationDetailResponse(
        **base.model_dump(),
        activities=[ApplicationActivityResponse.model_validate(a) for a in activities],
    )


@router.patch("/{application_id}/status", response_model=JobApplicationResponse)
def update_application_status(
    application_id: uuid.UUID,
    payload: JobApplicationStatusUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    app_row = _get_application_or_404(db, application_id, current_user)
    previous_status = app_row.status
    new_status = payload.status.value

    if (
        previous_status == new_status
        and not payload.note
        and payload.deadline_at is None
        and payload.interview_at is None
    ):
        return _serialize_application(db, app_row)

    app_row.status = new_status
    if new_status == ApplicationStatus.APPLIED.value and app_row.applied_at is None:
        app_row.applied_at = _utc_now()
    if payload.deadline_at is not None:
        app_row.deadline_at = payload.deadline_at
    if payload.interview_at is not None:
        app_row.interview_at = payload.interview_at
    app_row.updated_at = _utc_now()

    summary = f"Moved from '{previous_status}' to '{new_status}'"
    if payload.note:
        summary = f"{summary}: {payload.note}"

    _record_activity(
        db,
        application_id=app_row.id,
        user_id=current_user.id,
        activity_type="status_changed",
        from_status=previous_status,
        to_status=new_status,
        summary=summary,
        details={"note": payload.note} if payload.note else None,
    )
    record_audit_log(
        db,
        user_id=current_user.id,
        action="application.status_changed",
        resource_type="job_application",
        resource_id=app_row.id,
        details={"from_status": previous_status, "to_status": new_status},
    )
    db.commit()
    db.refresh(app_row)
    return _serialize_application(db, app_row)


@router.post("/{application_id}/prepare", response_model=JobApplicationResponse)
def prepare_application_materials(
    application_id: uuid.UUID,
    payload: ApplicationPrepareRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    app_row = _get_application_or_404(db, application_id, current_user)
    job = db.query(JobPosting).filter(JobPosting.id == app_row.job_posting_id).first()
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Job posting not found"
        )

    if payload and payload.tailored_resume_id:
        resume = (
            db.query(TailoredResume)
            .filter(
                TailoredResume.id == payload.tailored_resume_id,
                TailoredResume.user_id == current_user.id,
            )
            .first()
        )
        if not resume:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Tailored resume not found"
            )
        app_row.tailored_resume_id = resume.id

    profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == current_user.id).first()
    cover_letter, form_answers = generate_cover_letter_and_answers(
        user=current_user, profile=profile, job=job
    )

    app_row.cover_letter_text = cover_letter
    app_row.form_answers = form_answers
    app_row.review_status = ApplicationReviewStatus.PENDING_REVIEW.value
    app_row.reviewed_at = None
    app_row.updated_at = _utc_now()

    needs_review_count = sum(1 for item in form_answers if item.get("needs_review"))
    _record_activity(
        db,
        application_id=app_row.id,
        user_id=current_user.id,
        activity_type="assistant_prepared",
        summary=(
            f"Prepared cover letter and {len(form_answers)} form answers "
            f"({needs_review_count} requiring candidate review)"
        ),
        details={
            "fields_populated": len(form_answers),
            "needs_review_count": needs_review_count,
        },
    )
    record_audit_log(
        db,
        user_id=current_user.id,
        action="application.assistant_prepared",
        resource_type="job_application",
        resource_id=app_row.id,
        details={"job_posting_id": str(job.id)},
    )
    db.commit()
    db.refresh(app_row)
    return _serialize_application(db, app_row, job=job)


@router.put("/{application_id}/assistant", response_model=JobApplicationResponse)
def update_application_assistant_materials(
    application_id: uuid.UUID,
    payload: ApplicationAssistantUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    app_row = _get_application_or_404(db, application_id, current_user)
    app_row.cover_letter_text = payload.cover_letter_text
    app_row.form_answers = [item.model_dump() for item in payload.form_answers]
    if payload.notes is not None:
        app_row.notes = payload.notes

    previous_status = app_row.status
    if payload.approve_review:
        app_row.review_status = ApplicationReviewStatus.APPROVED.value
        app_row.reviewed_at = _utc_now()
        if app_row.status in {
            ApplicationStatus.SAVED.value,
            ApplicationStatus.MATCHED.value,
            ApplicationStatus.RESUME_GENERATED.value,
        }:
            app_row.status = ApplicationStatus.READY_TO_APPLY.value

        _record_activity(
            db,
            application_id=app_row.id,
            user_id=current_user.id,
            activity_type="review_approved",
            from_status=previous_status if previous_status != app_row.status else None,
            to_status=app_row.status if previous_status != app_row.status else None,
            summary="Candidate explicitly reviewed and approved cover letter and form answers",
        )
        record_audit_log(
            db,
            user_id=current_user.id,
            action="application.review_approved",
            resource_type="job_application",
            resource_id=app_row.id,
            details={"new_status": app_row.status},
        )
    else:
        app_row.review_status = ApplicationReviewStatus.PENDING_REVIEW.value
        app_row.reviewed_at = None
        _record_activity(
            db,
            application_id=app_row.id,
            user_id=current_user.id,
            activity_type="assistant_updated",
            summary="Updated cover letter and application form answers (pending review)",
        )

    app_row.updated_at = _utc_now()
    db.commit()
    db.refresh(app_row)
    return _serialize_application(db, app_row)


@router.get("/{application_id}/activities", response_model=list[ApplicationActivityResponse])
def list_application_activities(
    application_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    app_row = _get_application_or_404(db, application_id, current_user)
    rows = (
        db.query(ApplicationActivity)
        .filter(ApplicationActivity.application_id == app_row.id)
        .order_by(ApplicationActivity.created_at.desc())
        .all()
    )
    return [ApplicationActivityResponse.model_validate(a) for a in rows]


@router.post(
    "/{application_id}/activities",
    response_model=ApplicationActivityResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_application_note(
    application_id: uuid.UUID,
    payload: ApplicationNoteRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    app_row = _get_application_or_404(db, application_id, current_user)
    activity = _record_activity(
        db,
        application_id=app_row.id,
        user_id=current_user.id,
        activity_type="note_added",
        summary=payload.summary,
        details=payload.details,
    )
    app_row.updated_at = _utc_now()
    db.commit()
    db.refresh(activity)
    return ApplicationActivityResponse.model_validate(activity)
