import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.job import JobPosting
from app.models.profile import CandidateProfile
from app.models.tailored_resume import TailoredResume
from app.models.user import User
from app.schemas.resume import (
    ResumeTemplateInfo,
    TailoredResumeCompareResponse,
    TailoredResumeResponse,
    TailorResumeRequest,
    ValidateDraftRequest,
    ValidationReportSchema,
)
from app.services.audit import record_audit_log
from app.services.resume_exporter import generate_resume_docx, generate_resume_pdf
from app.services.resume_tailor import (
    RESUME_TEMPLATES,
    build_baseline_snapshot,
    get_template_list,
    tailor_resume_for_job,
    validate_factual_consistency,
)
from app.services.storage import get_storage_service

router = APIRouter(prefix="/resumes", tags=["resumes"])


def _get_profile_or_404(db: Session, user: User) -> CandidateProfile:
    profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    if not profile:
        profile = CandidateProfile(user_id=user.id, full_name=user.full_name)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


@router.get("/templates", response_model=list[ResumeTemplateInfo])
def list_resume_templates():
    return [ResumeTemplateInfo(**tpl) for tpl in get_template_list()]


@router.get("/tailored", response_model=list[TailoredResumeResponse])
def list_tailored_resumes(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(TailoredResume)
        .filter(TailoredResume.user_id == current_user.id)
        .order_by(TailoredResume.created_at.desc())
        .all()
    )
    return [TailoredResumeResponse.model_validate(r) for r in rows]


@router.post("/validate-draft", response_model=ValidationReportSchema)
def validate_resume_draft(
    payload: ValidateDraftRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_profile_or_404(db, current_user)
    baseline = build_baseline_snapshot(profile, current_user)
    report = validate_factual_consistency(baseline, payload.draft)
    return ValidationReportSchema(**report)


@router.post("/tailor", response_model=TailoredResumeResponse, status_code=status.HTTP_201_CREATED)
def create_tailored_resume(
    payload: TailorResumeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.template_id not in RESUME_TEMPLATES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown template_id '{payload.template_id}'",
        )

    job = db.query(JobPosting).filter(JobPosting.id == payload.job_posting_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job posting not found")

    profile = _get_profile_or_404(db, current_user)
    baseline, tailored_content, validation_report, diff_summary = tailor_resume_for_job(
        profile=profile,
        user=current_user,
        job=job,
        template_id=payload.template_id,
        proposed_overrides=payload.proposed_overrides,
    )

    if not validation_report["passed"]:
        record_audit_log(
            db,
            user_id=current_user.id,
            action="resume.tailor_rejected",
            resource_type="tailored_resume",
            details={
                "job_posting_id": str(job.id),
                "rejected_claims": validation_report["rejected_claims"],
            },
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "message": "Factual consistency check failed; unverified claims rejected.",
                "validation_report": validation_report,
            },
        )

    pdf_bytes = generate_resume_pdf(tailored_content, template_id=payload.template_id)
    docx_bytes = generate_resume_docx(tailored_content, template_id=payload.template_id)

    resume_id = uuid.uuid4()
    pdf_key = f"tailored/{current_user.id}/{resume_id}.pdf"
    docx_key = f"tailored/{current_user.id}/{resume_id}.docx"

    storage = get_storage_service()
    storage.upload_bytes(pdf_key, pdf_bytes, "application/pdf")
    storage.upload_bytes(
        docx_key,
        docx_bytes,
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )

    record = TailoredResume(
        id=resume_id,
        user_id=current_user.id,
        job_posting_id=job.id,
        template_id=payload.template_id,
        status="completed",
        baseline_snapshot=baseline,
        tailored_content=tailored_content,
        validation_report=validation_report,
        diff_summary=diff_summary,
        pdf_storage_key=pdf_key,
        docx_storage_key=docx_key,
        pdf_size_bytes=len(pdf_bytes),
        docx_size_bytes=len(docx_bytes),
    )
    db.add(record)
    record_audit_log(
        db,
        user_id=current_user.id,
        action="resume.tailor",
        resource_type="tailored_resume",
        resource_id=record.id,
        details={
            "job_posting_id": str(job.id),
            "template_id": payload.template_id,
            "checked_items": validation_report["checked_items"],
        },
    )
    db.commit()
    db.refresh(record)
    return TailoredResumeResponse.model_validate(record)


@router.get("/tailored/{tailored_id}", response_model=TailoredResumeResponse)
def get_tailored_resume(
    tailored_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = (
        db.query(TailoredResume)
        .filter(TailoredResume.id == tailored_id, TailoredResume.user_id == current_user.id)
        .first()
    )
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Tailored resume not found"
        )
    return TailoredResumeResponse.model_validate(record)


@router.get("/tailored/{tailored_id}/compare", response_model=TailoredResumeCompareResponse)
def compare_tailored_resume(
    tailored_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = (
        db.query(TailoredResume)
        .filter(TailoredResume.id == tailored_id, TailoredResume.user_id == current_user.id)
        .first()
    )
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Tailored resume not found"
        )
    return TailoredResumeCompareResponse(
        tailored_resume_id=record.id,
        job_posting_id=record.job_posting_id,
        template_id=record.template_id,
        baseline_snapshot=record.baseline_snapshot,
        tailored_content=record.tailored_content,
        diff_summary=record.diff_summary,
        validation_report=record.validation_report,
    )


@router.get("/tailored/{tailored_id}/download")
def download_tailored_resume(
    tailored_id: uuid.UUID,
    format: str = Query(default="pdf", pattern="^(pdf|docx)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = (
        db.query(TailoredResume)
        .filter(TailoredResume.id == tailored_id, TailoredResume.user_id == current_user.id)
        .first()
    )
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Tailored resume not found"
        )

    storage = get_storage_service()
    if format == "pdf":
        key = record.pdf_storage_key
        media_type = "application/pdf"
    else:
        key = record.docx_storage_key
        media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    if not key:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No {format.upper()} artifact stored for this resume",
        )

    try:
        data = storage.download_bytes(key)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    filename = f"tailored-resume-{record.template_id}-{str(record.id)[:8]}.{format}"
    return Response(
        content=data,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
