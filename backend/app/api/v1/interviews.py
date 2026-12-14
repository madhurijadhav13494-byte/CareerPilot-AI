import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.interview import (
    INTERVIEW_DOMAINS,
    InterviewMode,
    InterviewSessionStatus,
    MockInterviewSession,
)
from app.models.job import JobPosting
from app.models.profile import CandidateProfile
from app.models.user import User
from app.schemas.interview import (
    InterviewDomainsResponse,
    InterviewStartRequest,
    InterviewSubmitRequest,
    MockInterviewHistoryResponse,
    MockInterviewSessionResponse,
)
from app.services.audit import record_audit_log
from app.services.interview_agent import (
    evaluate_interview_responses,
    generate_interview_questions,
)

router = APIRouter(prefix="/interviews", tags=["interviews"])


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _serialize_session(
    session: MockInterviewSession, job: JobPosting | None
) -> MockInterviewSessionResponse:
    return MockInterviewSessionResponse(
        id=session.id,
        user_id=session.user_id,
        job_posting_id=session.job_posting_id,
        job_title=job.job_title if job else None,
        company=job.company if job else None,
        domain=session.domain,
        input_mode=session.input_mode,
        status=session.status,
        difficulty=session.difficulty,
        questions=session.questions or [],
        responses=session.responses or [],
        overall_score=session.overall_score,
        feedback_summary=session.feedback_summary,
        improvement_suggestions=session.improvement_suggestions,
        question_evaluations=session.question_evaluations,
        started_at=session.started_at,
        completed_at=session.completed_at,
        created_at=session.created_at,
        updated_at=session.updated_at,
    )


@router.get("/domains", response_model=InterviewDomainsResponse)
def list_interview_domains():
    return InterviewDomainsResponse(
        domains=INTERVIEW_DOMAINS,
        input_modes=[m.value for m in InterviewMode],
    )


@router.post(
    "/sessions",
    response_model=MockInterviewSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
def start_interview_session(
    payload: InterviewStartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job: JobPosting | None = None
    if payload.job_posting_id is not None:
        job = db.query(JobPosting).filter(JobPosting.id == payload.job_posting_id).first()
        if job is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Job posting not found",
            )

    profile = (
        db.query(CandidateProfile)
        .filter(CandidateProfile.user_id == current_user.id)
        .first()
    )

    resolved_difficulty, questions = generate_interview_questions(
        domain=payload.domain.value,
        job=job,
        profile=profile,
        difficulty=payload.difficulty,
        count=payload.question_count,
    )

    now = _utc_now()
    session = MockInterviewSession(
        user_id=current_user.id,
        job_posting_id=job.id if job else None,
        domain=payload.domain.value,
        input_mode=payload.input_mode.value,
        status=InterviewSessionStatus.IN_PROGRESS.value,
        difficulty=resolved_difficulty,
        questions=questions,
        responses=[],
        started_at=now,
    )
    db.add(session)
    db.flush()

    record_audit_log(
        db,
        user_id=current_user.id,
        action="interview.session_started",
        resource_type="mock_interview_session",
        resource_id=session.id,
        details={
            "domain": session.domain,
            "input_mode": session.input_mode,
            "job_posting_id": str(job.id) if job else None,
            "question_count": len(questions),
        },
    )
    db.commit()
    db.refresh(session)
    return _serialize_session(session, job)


@router.get("/sessions", response_model=MockInterviewHistoryResponse)
def list_interview_sessions(
    domain: str | None = Query(default=None),
    session_status: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    base_query = db.query(MockInterviewSession).filter(
        MockInterviewSession.user_id == current_user.id
    )
    if domain:
        base_query = base_query.filter(MockInterviewSession.domain == domain)
    if session_status:
        base_query = base_query.filter(MockInterviewSession.status == session_status)

    total = base_query.count()
    sessions = (
        base_query.order_by(MockInterviewSession.created_at.desc()).limit(limit).all()
    )

    job_ids = {s.job_posting_id for s in sessions if s.job_posting_id is not None}
    jobs_by_id: dict[uuid.UUID, JobPosting] = {}
    if job_ids:
        jobs = db.query(JobPosting).filter(JobPosting.id.in_(job_ids)).all()
        jobs_by_id = {j.id: j for j in jobs}

    completed_scores = [
        s.overall_score
        for s in sessions
        if s.status == InterviewSessionStatus.COMPLETED.value and s.overall_score is not None
    ]
    average_score = (
        round(sum(completed_scores) / len(completed_scores), 1)
        if completed_scores
        else None
    )

    items = [
        _serialize_session(s, jobs_by_id.get(s.job_posting_id) if s.job_posting_id else None)
        for s in sessions
    ]
    return MockInterviewHistoryResponse(
        items=items,
        total=total,
        completed_count=len(completed_scores),
        average_score=average_score,
        domains=INTERVIEW_DOMAINS,
    )


@router.get("/sessions/{session_id}", response_model=MockInterviewSessionResponse)
def get_interview_session(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = (
        db.query(MockInterviewSession)
        .filter(
            MockInterviewSession.id == session_id,
            MockInterviewSession.user_id == current_user.id,
        )
        .first()
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mock interview session not found",
        )
    job = (
        db.query(JobPosting).filter(JobPosting.id == session.job_posting_id).first()
        if session.job_posting_id
        else None
    )
    return _serialize_session(session, job)


@router.post("/sessions/{session_id}/submit", response_model=MockInterviewSessionResponse)
def submit_interview_session(
    session_id: uuid.UUID,
    payload: InterviewSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = (
        db.query(MockInterviewSession)
        .filter(
            MockInterviewSession.id == session_id,
            MockInterviewSession.user_id == current_user.id,
        )
        .first()
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mock interview session not found",
        )
    if session.status == InterviewSessionStatus.COMPLETED.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mock interview session is already completed",
        )

    valid_question_ids = {q["id"] for q in (session.questions or [])}
    now = _utc_now()
    submitted_records: list[dict] = []
    for item in payload.responses:
        if item.question_id not in valid_question_ids:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Unknown question_id '{item.question_id}' for this session",
            )
        submitted_records.append(
            {
                "question_id": item.question_id,
                "answer_text": item.answer_text.strip(),
                "input_mode": item.input_mode.value,
                "transcript_confidence": item.transcript_confidence,
                "duration_seconds": item.duration_seconds,
                "submitted_at": now.isoformat(),
            }
        )

    job = (
        db.query(JobPosting).filter(JobPosting.id == session.job_posting_id).first()
        if session.job_posting_id
        else None
    )

    evaluation = evaluate_interview_responses(
        domain=session.domain,
        questions=session.questions or [],
        responses=submitted_records,
        job=job,
    )

    session.responses = submitted_records
    session.overall_score = evaluation["overall_score"]
    session.feedback_summary = evaluation["feedback_summary"]
    session.improvement_suggestions = evaluation["improvement_suggestions"]
    session.question_evaluations = evaluation["question_evaluations"]
    session.status = InterviewSessionStatus.COMPLETED.value
    session.completed_at = now

    record_audit_log(
        db,
        user_id=current_user.id,
        action="interview.session_evaluated",
        resource_type="mock_interview_session",
        resource_id=session.id,
        details={
            "domain": session.domain,
            "overall_score": session.overall_score,
            "response_count": len(submitted_records),
        },
    )
    db.commit()
    db.refresh(session)
    return _serialize_session(session, job)
