import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.security import decrypt_token, encrypt_token
from app.models.job import JobPosting
from app.models.outreach import (
    LinkedInOutreachDraft,
    OutreachEmailDraft,
    OutreachEmailStatus,
    RecruiterContact,
)
from app.models.profile import CandidateProfile
from app.models.tailored_resume import TailoredResume
from app.models.user import ConnectedAccount, User
from app.schemas.outreach import (
    EmailDraftApproveRequest,
    EmailDraftCreateRequest,
    EmailDraftUpdateRequest,
    GmailConnectRequest,
    GmailConnectUrlResponse,
    GmailStatusResponse,
    LinkedInGenerateRequest,
    LinkedInOutreachDraftResponse,
    OutreachEmailDraftResponse,
    RecruiterContactResponse,
    RecruiterDiscoverRequest,
)
from app.services.audit import record_audit_log
from app.services.gmail_service import (
    GMAIL_SCOPES,
    GmailOAuthService,
    get_gmail_oauth_service,
)
from app.services.outreach_generator import (
    generate_email_draft_content,
    generate_linkedin_outreach_texts,
)
from app.services.recruiter_discovery import (
    RecruiterDiscoveryService,
    get_recruiter_discovery_service,
)
from app.services.storage import StorageService, get_storage_service

router = APIRouter(prefix="/outreach", tags=["outreach"])


def _get_gmail_account(db: Session, user_id: uuid.UUID) -> ConnectedAccount | None:
    return (
        db.query(ConnectedAccount)
        .filter(
            ConnectedAccount.user_id == user_id,
            ConnectedAccount.provider == "gmail",
        )
        .first()
    )


def _decode_gmail_payload(account: ConnectedAccount) -> dict:
    try:
        raw = decrypt_token(account.encrypted_token_reference)
        data = json.loads(raw)
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {"access_token": "", "email": None, "scopes": list(GMAIL_SCOPES)}


@router.get("/recruiters", response_model=list[RecruiterContactResponse])
def list_recruiters(
    company: str | None = Query(default=None),
    job_posting_id: uuid.UUID | None = Query(default=None),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(RecruiterContact)
    if company:
        query = query.filter(func.lower(RecruiterContact.company).contains(company.lower().strip()))
    if job_posting_id:
        job = db.query(JobPosting).filter(JobPosting.id == job_posting_id).first()
        if job:
            query = query.filter(
                (RecruiterContact.job_posting_id == job_posting_id)
                | (func.lower(RecruiterContact.company) == job.company.lower())
            )
        else:
            query = query.filter(RecruiterContact.job_posting_id == job_posting_id)

    return query.order_by(RecruiterContact.created_at.desc()).all()


@router.post("/recruiters/discover", response_model=list[RecruiterContactResponse])
def discover_recruiters(
    payload: RecruiterDiscoverRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    discovery_service: RecruiterDiscoveryService = Depends(get_recruiter_discovery_service),
):
    contacts = discovery_service.discover(
        db,
        company=payload.company,
        job_posting_id=payload.job_posting_id,
    )
    record_audit_log(
        db,
        user_id=current_user.id,
        action="recruiter.discover",
        resource_type="recruiter_contact",
        details={
            "company": payload.company,
            "job_posting_id": str(payload.job_posting_id) if payload.job_posting_id else None,
            "count": len(contacts),
        },
    )
    db.commit()
    return contacts


@router.get("/gmail/status", response_model=GmailStatusResponse)
def get_gmail_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    account = _get_gmail_account(db, current_user.id)
    if not account:
        return GmailStatusResponse(connected=False)

    payload = _decode_gmail_payload(account)
    return GmailStatusResponse(
        connected=True,
        email=payload.get("email"),
        scopes=payload.get("scopes") or list(GMAIL_SCOPES),
        connected_at=account.updated_at,
    )


@router.get("/gmail/connect-url", response_model=GmailConnectUrlResponse)
def get_gmail_connect_url(
    redirect_uri: str | None = Query(default=None),
    _: User = Depends(get_current_user),
    gmail_service: GmailOAuthService = Depends(get_gmail_oauth_service),
):
    auth_url, effective_redirect, configured = gmail_service.build_authorization_url(
        redirect_uri=redirect_uri
    )
    return GmailConnectUrlResponse(
        authorization_url=auth_url,
        redirect_uri=effective_redirect,
        scopes=list(GMAIL_SCOPES),
        configured=configured,
    )


@router.post("/gmail/connect", response_model=GmailStatusResponse)
def connect_gmail(
    payload: GmailConnectRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    gmail_service: GmailOAuthService = Depends(get_gmail_oauth_service),
):
    oauth_result = gmail_service.exchange_code(
        code=payload.code,
        redirect_uri=payload.redirect_uri,
    )
    token_blob = json.dumps(
        {
            "access_token": oauth_result.access_token,
            "refresh_token": oauth_result.refresh_token,
            "email": oauth_result.email,
            "scopes": oauth_result.scopes,
        }
    )
    encrypted = encrypt_token(token_blob)

    account = _get_gmail_account(db, current_user.id)
    if account:
        account.provider_account_id = oauth_result.sub
        account.encrypted_token_reference = encrypted
    else:
        account = ConnectedAccount(
            user_id=current_user.id,
            provider="gmail",
            provider_account_id=oauth_result.sub,
            encrypted_token_reference=encrypted,
        )
        db.add(account)

    record_audit_log(
        db,
        user_id=current_user.id,
        action="gmail.connect",
        resource_type="connected_account",
        details={"email": oauth_result.email, "scopes": oauth_result.scopes},
    )
    db.commit()
    db.refresh(account)

    return GmailStatusResponse(
        connected=True,
        email=oauth_result.email,
        scopes=oauth_result.scopes,
        connected_at=account.updated_at,
    )


@router.delete("/gmail/disconnect", response_model=GmailStatusResponse)
def disconnect_gmail(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    account = _get_gmail_account(db, current_user.id)
    if account:
        db.delete(account)
        record_audit_log(
            db,
            user_id=current_user.id,
            action="gmail.disconnect",
            resource_type="connected_account",
            resource_id=account.id,
        )
        db.commit()
    return GmailStatusResponse(connected=False)


@router.get("/emails", response_model=list[OutreachEmailDraftResponse])
def list_email_drafts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(OutreachEmailDraft)
        .filter(OutreachEmailDraft.user_id == current_user.id)
        .order_by(OutreachEmailDraft.created_at.desc())
        .all()
    )


@router.post(
    "/emails/draft",
    response_model=OutreachEmailDraftResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_email_draft(
    payload: EmailDraftCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    recruiter: RecruiterContact | None = None
    if payload.recruiter_id is not None:
        recruiter = (
            db.query(RecruiterContact).filter(RecruiterContact.id == payload.recruiter_id).first()
        )
        if not recruiter:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Recruiter contact not found",
            )

    job: JobPosting | None = None
    if payload.job_posting_id is not None:
        job = db.query(JobPosting).filter(JobPosting.id == payload.job_posting_id).first()
        if not job:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Job posting not found",
            )

    if payload.tailored_resume_id is not None:
        tailored = (
            db.query(TailoredResume)
            .filter(
                TailoredResume.id == payload.tailored_resume_id,
                TailoredResume.user_id == current_user.id,
            )
            .first()
        )
        if not tailored:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Tailored resume not found",
            )

    recipient_email = (
        str(payload.recipient_email)
        if payload.recipient_email
        else (recruiter.public_email if recruiter else None)
    )
    if not recipient_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A recipient email or recruiter with a public email is required",
        )

    profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == current_user.id).first()
    generated_subject, generated_body = generate_email_draft_content(
        profile=profile,
        recruiter=recruiter,
        job=job,
    )

    draft = OutreachEmailDraft(
        user_id=current_user.id,
        recruiter_id=recruiter.id if recruiter else None,
        job_posting_id=job.id if job else None,
        tailored_resume_id=payload.tailored_resume_id,
        recipient_email=recipient_email,
        recipient_name=payload.recipient_name or (recruiter.full_name if recruiter else None),
        subject=(payload.subject or generated_subject).strip(),
        body_text=(payload.body_text or generated_body).strip(),
        attachment_format=payload.attachment_format,
        status=OutreachEmailStatus.DRAFT.value,
    )
    db.add(draft)
    db.flush()

    record_audit_log(
        db,
        user_id=current_user.id,
        action="outreach.email_draft_created",
        resource_type="outreach_email_draft",
        resource_id=draft.id,
        details={
            "recipient_email": draft.recipient_email,
            "tailored_resume_id": str(draft.tailored_resume_id)
            if draft.tailored_resume_id
            else None,
        },
    )
    db.commit()
    db.refresh(draft)
    return draft


@router.patch("/emails/{draft_id}", response_model=OutreachEmailDraftResponse)
def update_email_draft(
    draft_id: uuid.UUID,
    payload: EmailDraftUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    draft = (
        db.query(OutreachEmailDraft)
        .filter(
            OutreachEmailDraft.id == draft_id,
            OutreachEmailDraft.user_id == current_user.id,
        )
        .first()
    )
    if not draft:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email draft not found")

    if draft.status != OutreachEmailStatus.DRAFT.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only drafts in draft state can be edited",
        )

    if payload.tailored_resume_id is not None:
        tailored = (
            db.query(TailoredResume)
            .filter(
                TailoredResume.id == payload.tailored_resume_id,
                TailoredResume.user_id == current_user.id,
            )
            .first()
        )
        if not tailored:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Tailored resume not found",
            )
        draft.tailored_resume_id = payload.tailored_resume_id

    if payload.recipient_email is not None:
        draft.recipient_email = str(payload.recipient_email)
    if payload.recipient_name is not None:
        draft.recipient_name = payload.recipient_name
    if payload.subject is not None:
        draft.subject = payload.subject.strip()
    if payload.body_text is not None:
        draft.body_text = payload.body_text.strip()
    if payload.attachment_format is not None:
        draft.attachment_format = payload.attachment_format

    db.commit()
    db.refresh(draft)
    return draft


@router.post("/emails/{draft_id}/approve", response_model=OutreachEmailDraftResponse)
def approve_and_send_email(
    draft_id: uuid.UUID,
    payload: EmailDraftApproveRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    gmail_service: GmailOAuthService = Depends(get_gmail_oauth_service),
    storage: StorageService = Depends(get_storage_service),
):
    if not payload.approved:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit approval (approved=true) is required before sending outreach emails",
        )

    draft = (
        db.query(OutreachEmailDraft)
        .filter(
            OutreachEmailDraft.id == draft_id,
            OutreachEmailDraft.user_id == current_user.id,
        )
        .first()
    )
    if not draft:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email draft not found")

    if draft.status == OutreachEmailStatus.APPROVED_SENT.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This outreach email has already been approved and sent",
        )

    account = _get_gmail_account(db, current_user.id)
    if not account:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Gmail account must be connected before sending outreach emails",
        )

    token_data = _decode_gmail_payload(account)
    access_token = token_data.get("access_token")
    sender_email = token_data.get("email") or current_user.email
    if not access_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Connected Gmail OAuth token is missing or invalid",
        )

    attachment_bytes: bytes | None = None
    attachment_filename: str | None = None
    attachment_mime: tuple[str, str] = ("application", "pdf")

    if draft.tailored_resume_id is not None:
        tailored = (
            db.query(TailoredResume)
            .filter(
                TailoredResume.id == draft.tailored_resume_id,
                TailoredResume.user_id == current_user.id,
            )
            .first()
        )
        if tailored:
            if draft.attachment_format == "docx" and tailored.docx_storage_key:
                attachment_bytes = storage.download_bytes(tailored.docx_storage_key)
                attachment_filename = "tailored-resume.docx"
                attachment_mime = (
                    "application",
                    "vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            elif tailored.pdf_storage_key:
                attachment_bytes = storage.download_bytes(tailored.pdf_storage_key)
                attachment_filename = "tailored-resume.pdf"
                attachment_mime = ("application", "pdf")

    now = datetime.now(timezone.utc)
    message_id = gmail_service.send_message(
        access_token=access_token,
        sender_email=sender_email,
        recipient_email=draft.recipient_email,
        subject=draft.subject,
        body_text=draft.body_text,
        attachment_bytes=attachment_bytes,
        attachment_filename=attachment_filename,
        attachment_mime=attachment_mime,
    )

    draft.status = OutreachEmailStatus.APPROVED_SENT.value
    draft.approved_at = now
    draft.sent_at = now
    draft.gmail_message_id = message_id
    draft.error_message = None

    record_audit_log(
        db,
        user_id=current_user.id,
        action="outreach.email_sent",
        resource_type="outreach_email_draft",
        resource_id=draft.id,
        details={
            "recipient_email": draft.recipient_email,
            "gmail_message_id": message_id,
            "has_attachment": attachment_bytes is not None,
            "attachment_format": draft.attachment_format if attachment_bytes is not None else None,
        },
    )
    db.commit()
    db.refresh(draft)
    return draft


@router.get("/linkedin", response_model=list[LinkedInOutreachDraftResponse])
def list_linkedin_drafts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(LinkedInOutreachDraft)
        .filter(LinkedInOutreachDraft.user_id == current_user.id)
        .order_by(LinkedInOutreachDraft.created_at.desc())
        .all()
    )


@router.post(
    "/linkedin/generate",
    response_model=LinkedInOutreachDraftResponse,
    status_code=status.HTTP_201_CREATED,
)
def generate_linkedin_draft(
    payload: LinkedInGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    recruiter = (
        db.query(RecruiterContact).filter(RecruiterContact.id == payload.recruiter_id).first()
    )
    if not recruiter:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recruiter contact not found",
        )

    job: JobPosting | None = None
    if payload.job_posting_id is not None:
        job = db.query(JobPosting).filter(JobPosting.id == payload.job_posting_id).first()
        if not job:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Job posting not found",
            )

    profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == current_user.id).first()
    connection_note, follow_up_message = generate_linkedin_outreach_texts(
        profile=profile,
        recruiter=recruiter,
        job=job,
    )

    draft = LinkedInOutreachDraft(
        user_id=current_user.id,
        recruiter_id=recruiter.id,
        job_posting_id=job.id if job else None,
        connection_note=connection_note,
        follow_up_message=follow_up_message,
        connection_note_length=len(connection_note),
        follow_up_length=len(follow_up_message),
        copied_count=0,
    )
    db.add(draft)
    db.flush()

    record_audit_log(
        db,
        user_id=current_user.id,
        action="outreach.linkedin_generated",
        resource_type="linkedin_outreach_draft",
        resource_id=draft.id,
        details={
            "recruiter_id": str(recruiter.id),
            "connection_note_length": draft.connection_note_length,
            "follow_up_length": draft.follow_up_length,
        },
    )
    db.commit()
    db.refresh(draft)
    return draft


@router.post("/linkedin/{draft_id}/copied", response_model=LinkedInOutreachDraftResponse)
def mark_linkedin_copied(
    draft_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    draft = (
        db.query(LinkedInOutreachDraft)
        .filter(
            LinkedInOutreachDraft.id == draft_id,
            LinkedInOutreachDraft.user_id == current_user.id,
        )
        .first()
    )
    if not draft:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="LinkedIn outreach draft not found",
        )

    draft.copied_count += 1
    record_audit_log(
        db,
        user_id=current_user.id,
        action="outreach.linkedin_copied",
        resource_type="linkedin_outreach_draft",
        resource_id=draft.id,
    )
    db.commit()
    db.refresh(draft)
    return draft


@router.post("/emails/{draft_id}/mark-replied", response_model=OutreachEmailDraftResponse)
def mark_outreach_email_replied(
    draft_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    draft = (
        db.query(OutreachEmailDraft)
        .filter(
            OutreachEmailDraft.id == draft_id,
            OutreachEmailDraft.user_id == current_user.id,
        )
        .first()
    )
    if not draft:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Outreach email draft not found",
        )
    if draft.reply_detected_at is None:
        draft.reply_detected_at = datetime.now(timezone.utc)
        record_audit_log(
            db,
            user_id=current_user.id,
            action="outreach.reply_detected",
            resource_type="outreach_email_draft",
            resource_id=draft.id,
        )
        db.commit()
        db.refresh(draft)
    return draft
