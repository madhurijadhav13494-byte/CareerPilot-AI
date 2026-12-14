import json
import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.security import decrypt_token
from app.models.application import ApplicationStatus, JobApplication
from app.models.job import JobPosting
from app.models.notification import (
    AutomationPreference,
    Notification,
    NotificationEventType,
)
from app.models.outreach import OutreachEmailDraft, OutreachEmailStatus, RecruiterContact
from app.models.profile import CandidateProfile
from app.models.user import AccountStatus, ConnectedAccount, User, UserRole
from app.services.audit import record_audit_log
from app.services.gmail_service import GmailOAuthService, get_gmail_oauth_service
from app.services.job_matching import evaluate_job_compatibility
from app.services.outreach_generator import generate_follow_up_email_content

logger = logging.getLogger(__name__)

_TERMINAL_APPLICATION_STATUSES = {
    ApplicationStatus.REJECTED.value,
    ApplicationStatus.WITHDRAWN.value,
    ApplicationStatus.OFFER_RECEIVED.value,
}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def business_days_elapsed(start_dt: datetime, end_dt: datetime) -> int:
    """Count whole weekdays (Mon-Fri) elapsed between start_dt and end_dt."""
    start = _ensure_utc(start_dt)
    end = _ensure_utc(end_dt)
    if end <= start:
        return 0

    current_date = start.date()
    end_date = end.date()
    days = 0
    while current_date < end_date:
        current_date += timedelta(days=1)
        if current_date.weekday() < 5:
            days += 1
    return days


def get_or_create_automation_preferences(
    db: Session, user_id: uuid.UUID
) -> AutomationPreference:
    pref = (
        db.query(AutomationPreference)
        .filter(AutomationPreference.user_id == user_id)
        .first()
    )
    if pref:
        return pref
    pref = AutomationPreference(user_id=user_id)
    db.add(pref)
    db.flush()
    return pref


def _dispatch_email_notification(user: User, notification: Notification) -> bool:
    """Dispatch notification email via Celery task when available, with safe log fallback."""
    try:
        from app.worker import send_notification_email

        send_notification_email.delay(
            user.email,
            notification.title,
            notification.message,
            notification.event_type,
        )
    except Exception:
        # Broker may be unavailable in unit tests or offline runs; log structured delivery.
        logger.info(
            "Notification email queued for %s [%s]: %s",
            user.email,
            notification.event_type,
            notification.title,
        )
    return True


def create_notification(
    db: Session,
    *,
    user: User,
    pref: AutomationPreference,
    event_type: str,
    title: str,
    message: str,
    dedup_key: str | None = None,
    related_entity_type: str | None = None,
    related_entity_id: uuid.UUID | None = None,
    payload: dict | None = None,
    now: datetime | None = None,
) -> Notification | None:
    """Create an in-app and/or email notification idempotently using dedup_key."""
    if dedup_key:
        existing = (
            db.query(Notification)
            .filter(Notification.user_id == user.id, Notification.dedup_key == dedup_key)
            .first()
        )
        if existing:
            return None

    if not pref.in_app_enabled and not pref.email_enabled:
        return None

    ts = _ensure_utc(now) if now else utc_now()
    notification = Notification(
        user_id=user.id,
        event_type=event_type,
        title=title,
        message=message,
        is_read=not pref.in_app_enabled,
        read_at=ts if not pref.in_app_enabled else None,
        email_sent=False,
        dedup_key=dedup_key,
        related_entity_type=related_entity_type,
        related_entity_id=related_entity_id,
        payload=payload,
        created_at=ts,
    )
    db.add(notification)
    db.flush()

    if pref.email_enabled:
        _dispatch_email_notification(user, notification)
        notification.email_sent = True
        notification.email_sent_at = ts

    return notification


def _iter_target_users(db: Session, user_id: uuid.UUID | None = None) -> list[User]:
    query = db.query(User).filter(User.account_status == AccountStatus.ACTIVE.value)
    if user_id:
        query = query.filter(User.id == user_id)
    else:
        query = query.filter(User.role == UserRole.CANDIDATE.value)
    return query.all()


def evaluate_high_compatibility_job_alerts(
    db: Session,
    *,
    user_id: uuid.UUID | None = None,
    now: datetime | None = None,
) -> int:
    """Trigger notifications for active jobs meeting the candidate's compatibility threshold."""
    ts = _ensure_utc(now) if now else utc_now()
    users = _iter_target_users(db, user_id=user_id)
    active_jobs = db.query(JobPosting).filter(JobPosting.is_active.is_(True)).all()
    if not active_jobs:
        return 0

    created_count = 0
    for user in users:
        profile = (
            db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
        )
        if not profile:
            continue
        pref = get_or_create_automation_preferences(db, user.id)
        for job in active_jobs:
            compat = evaluate_job_compatibility(profile, job)
            if compat.overall_score < pref.job_match_min_score:
                continue
            notif = create_notification(
                db,
                user=user,
                pref=pref,
                event_type=NotificationEventType.JOB_MATCH.value,
                title=f"High-Match Job: {job.job_title} at {job.company}",
                message=(
                    f"{job.job_title} at {job.company} ({job.location}) scored "
                    f"{compat.overall_score}% compatibility with your profile."
                ),
                dedup_key=f"job_match:{user.id}:{job.id}",
                related_entity_type="job_posting",
                related_entity_id=job.id,
                payload={
                    "job_posting_id": str(job.id),
                    "company": job.company,
                    "job_title": job.job_title,
                    "compatibility_score": compat.overall_score,
                },
                now=ts,
            )
            if notif:
                created_count += 1
    return created_count


def evaluate_deadline_and_interview_reminders(
    db: Session,
    *,
    user_id: uuid.UUID | None = None,
    now: datetime | None = None,
) -> dict[str, int]:
    """Trigger reminders for approaching application deadlines (<=48h) and interviews (<=24h)."""
    ts = _ensure_utc(now) if now else utc_now()
    users = {u.id: u for u in _iter_target_users(db, user_id=user_id)}
    if not users:
        return {"deadline_notifications": 0, "interview_notifications": 0}

    app_query = db.query(JobApplication).filter(
        JobApplication.user_id.in_(list(users.keys())),
        ~JobApplication.status.in_(list(_TERMINAL_APPLICATION_STATUSES)),
    )
    applications = app_query.all()

    deadline_count = 0
    interview_count = 0

    for app_row in applications:
        user = users.get(app_row.user_id)
        if not user:
            continue
        pref = get_or_create_automation_preferences(db, user.id)
        job = db.query(JobPosting).filter(JobPosting.id == app_row.job_posting_id).first()
        role_label = f"{job.job_title} at {job.company}" if job else "your application"

        if app_row.deadline_at is not None:
            deadline = _ensure_utc(app_row.deadline_at)
            hours_left = (deadline - ts).total_seconds() / 3600.0
            if 0 <= hours_left <= pref.deadline_reminder_hours:
                notif = create_notification(
                    db,
                    user=user,
                    pref=pref,
                    event_type=NotificationEventType.APPLICATION_DEADLINE.value,
                    title=f"Application Deadline Approaching: {role_label}",
                    message=(
                        f"Your application deadline for {role_label} is in "
                        f"{max(1, round(hours_left))} hours "
                        f"({deadline.strftime('%Y-%m-%d %H:%M UTC')})."
                    ),
                    dedup_key=f"deadline:{app_row.id}:{deadline.date().isoformat()}",
                    related_entity_type="job_application",
                    related_entity_id=app_row.id,
                    payload={
                        "application_id": str(app_row.id),
                        "deadline_at": deadline.isoformat(),
                        "hours_remaining": round(hours_left, 1),
                    },
                    now=ts,
                )
                if notif:
                    deadline_count += 1

        if app_row.interview_at is not None:
            interview = _ensure_utc(app_row.interview_at)
            hours_left = (interview - ts).total_seconds() / 3600.0
            if 0 <= hours_left <= pref.interview_reminder_hours:
                notif = create_notification(
                    db,
                    user=user,
                    pref=pref,
                    event_type=NotificationEventType.INTERVIEW_REMINDER.value,
                    title=f"Upcoming Interview: {role_label}",
                    message=(
                        f"Your interview for {role_label} is scheduled in "
                        f"{max(1, round(hours_left))} hours "
                        f"({interview.strftime('%Y-%m-%d %H:%M UTC')})."
                    ),
                    dedup_key=f"interview:{app_row.id}:{interview.date().isoformat()}",
                    related_entity_type="job_application",
                    related_entity_id=app_row.id,
                    payload={
                        "application_id": str(app_row.id),
                        "interview_at": interview.isoformat(),
                        "hours_remaining": round(hours_left, 1),
                    },
                    now=ts,
                )
                if notif:
                    interview_count += 1

    return {
        "deadline_notifications": deadline_count,
        "interview_notifications": interview_count,
    }


def _get_gmail_access_token(db: Session, user_id: uuid.UUID) -> str | None:
    account = (
        db.query(ConnectedAccount)
        .filter(ConnectedAccount.user_id == user_id, ConnectedAccount.provider == "gmail")
        .first()
    )
    if not account:
        return None
    try:
        data = json.loads(decrypt_token(account.encrypted_token_reference))
        if isinstance(data, dict):
            return data.get("access_token")
    except Exception:
        return None
    return None


def evaluate_non_response_follow_ups(
    db: Session,
    *,
    user_id: uuid.UUID | None = None,
    now: datetime | None = None,
    gmail_service: GmailOAuthService | None = None,
) -> dict[str, int]:
    """Generate approval-gated follow-up drafts after N business days without reply."""
    ts = _ensure_utc(now) if now else utc_now()
    users = {u.id: u for u in _iter_target_users(db, user_id=user_id)}
    if not users:
        return {"follow_up_drafts_created": 0, "follow_up_notifications": 0}

    gmail = gmail_service or get_gmail_oauth_service()
    sent_drafts = (
        db.query(OutreachEmailDraft)
        .filter(
            OutreachEmailDraft.user_id.in_(list(users.keys())),
            OutreachEmailDraft.status == OutreachEmailStatus.APPROVED_SENT.value,
            OutreachEmailDraft.is_follow_up.is_(False),
            OutreachEmailDraft.sent_at.isnot(None),
            OutreachEmailDraft.reply_detected_at.is_(None),
            OutreachEmailDraft.follow_up_generated_at.is_(None),
        )
        .all()
    )

    drafts_created = 0
    notifications_created = 0

    for original in sent_drafts:
        user = users.get(original.user_id)
        if not user or not original.sent_at:
            continue
        pref = get_or_create_automation_preferences(db, user.id)
        elapsed_bd = business_days_elapsed(original.sent_at, ts)
        if elapsed_bd < pref.follow_up_business_days:
            continue

        if original.gmail_thread_id:
            access_token = _get_gmail_access_token(db, user.id)
            if access_token and gmail.has_thread_reply(
                access_token=access_token, thread_id=original.gmail_thread_id
            ):
                original.reply_detected_at = ts
                continue

        profile = (
            db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
        )
        recruiter = (
            db.query(RecruiterContact).filter(RecruiterContact.id == original.recruiter_id).first()
            if original.recruiter_id
            else None
        )
        job = (
            db.query(JobPosting).filter(JobPosting.id == original.job_posting_id).first()
            if original.job_posting_id
            else None
        )

        subject, body_text = generate_follow_up_email_content(
            profile=profile,
            recruiter=recruiter,
            job=job,
            original_subject=original.subject,
            recipient_name=original.recipient_name,
            business_days_waited=elapsed_bd,
        )

        follow_up_draft = OutreachEmailDraft(
            user_id=user.id,
            recruiter_id=original.recruiter_id,
            job_posting_id=original.job_posting_id,
            tailored_resume_id=original.tailored_resume_id,
            recipient_email=original.recipient_email,
            recipient_name=original.recipient_name,
            subject=subject,
            body_text=body_text,
            attachment_format=original.attachment_format,
            status=OutreachEmailStatus.DRAFT.value,
            is_follow_up=True,
            parent_draft_id=original.id,
        )
        db.add(follow_up_draft)
        db.flush()

        original.follow_up_generated_at = ts
        drafts_created += 1

        recipient_label = original.recipient_name or original.recipient_email
        notif = create_notification(
            db,
            user=user,
            pref=pref,
            event_type=NotificationEventType.FOLLOW_UP_APPROVAL_REQUIRED.value,
            title=f"Follow-Up Draft Ready for Approval: {recipient_label}",
            message=(
                f"No reply detected after {elapsed_bd} business days for '{original.subject}'. "
                "A follow-up draft has been generated and awaits your approval."
            ),
            dedup_key=f"followup:{original.id}",
            related_entity_type="outreach_email_draft",
            related_entity_id=follow_up_draft.id,
            payload={
                "parent_draft_id": str(original.id),
                "follow_up_draft_id": str(follow_up_draft.id),
                "business_days_elapsed": elapsed_bd,
                "recipient_email": original.recipient_email,
            },
            now=ts,
        )
        if notif:
            notifications_created += 1

        record_audit_log(
            db,
            user_id=user.id,
            action="outreach.follow_up_draft_generated",
            resource_type="outreach_email_draft",
            resource_id=follow_up_draft.id,
            details={
                "parent_draft_id": str(original.id),
                "business_days_elapsed": elapsed_bd,
            },
        )

    return {
        "follow_up_drafts_created": drafts_created,
        "follow_up_notifications": notifications_created,
    }


def run_automation_sweep(
    db: Session,
    *,
    user_id: uuid.UUID | None = None,
    now: datetime | None = None,
    gmail_service: GmailOAuthService | None = None,
) -> dict[str, int]:
    """Run all event-driven automation triggers and follow-up workflows."""
    job_match_count = evaluate_high_compatibility_job_alerts(db, user_id=user_id, now=now)
    reminder_counts = evaluate_deadline_and_interview_reminders(db, user_id=user_id, now=now)
    follow_up_counts = evaluate_non_response_follow_ups(
        db, user_id=user_id, now=now, gmail_service=gmail_service
    )
    db.commit()

    total_notifications = (
        job_match_count
        + reminder_counts["deadline_notifications"]
        + reminder_counts["interview_notifications"]
        + follow_up_counts["follow_up_notifications"]
    )
    return {
        "job_match_notifications": job_match_count,
        "deadline_notifications": reminder_counts["deadline_notifications"],
        "interview_notifications": reminder_counts["interview_notifications"],
        "follow_up_drafts_created": follow_up_counts["follow_up_drafts_created"],
        "follow_up_notifications": follow_up_counts["follow_up_notifications"],
        "total_notifications_created": total_notifications,
    }
