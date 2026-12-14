import logging

from celery import Celery

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.services.automation import evaluate_non_response_follow_ups, run_automation_sweep
from app.services.job_ingestion import expire_stale_jobs, run_ingestion_pipeline

logger = logging.getLogger(__name__)
settings = get_settings()

celery_app = Celery(
    "careerpilot",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    beat_schedule={
        "ingest-jobs-hourly": {
            "task": "careerpilot.ingest_jobs_from_providers",
            "schedule": 3600.0,
        },
        "expire-stale-jobs-hourly": {
            "task": "careerpilot.expire_stale_jobs",
            "schedule": 3600.0,
        },
        "evaluate-automation-triggers": {
            "task": "careerpilot.run_automation_sweep",
            "schedule": 900.0,
        },
        "evaluate-follow-up-workflows": {
            "task": "careerpilot.run_follow_up_sweep",
            "schedule": 3600.0,
        },
    },
)


@celery_app.task(name="careerpilot.send_verification_email")
def send_verification_email(email: str, token: str) -> dict[str, str]:
    """Dispatch an account verification email notification."""
    logger.info("Verification email queued for %s (token=%s...)", email, token[:8])
    return {"status": "queued", "email": email}


@celery_app.task(name="careerpilot.send_password_reset_email")
def send_password_reset_email(email: str, token: str) -> dict[str, str]:
    """Dispatch a password reset email notification."""
    logger.info("Password reset email queued for %s (token=%s...)", email, token[:8])
    return {"status": "queued", "email": email}


@celery_app.task(name="careerpilot.ingest_jobs_from_providers")
def ingest_jobs_from_providers(providers: list[str] | None = None) -> dict[str, int]:
    """Scheduled worker task to ingest, normalize, deduplicate, and expire job postings."""
    db = SessionLocal()
    try:
        runs = run_ingestion_pipeline(db, providers=providers)
        return {
            "runs": len(runs),
            "fetched": sum(r.fetched_count for r in runs),
            "created": sum(r.created_count for r in runs),
            "deduplicated": sum(r.deduplicated_count for r in runs),
            "expired": sum(r.expired_count for r in runs),
        }
    finally:
        db.close()


@celery_app.task(name="careerpilot.expire_stale_jobs")
def expire_stale_jobs_task(max_age_days: int = 30) -> dict[str, int]:
    """Scheduled worker task to mark expired or stale job listings as inactive."""
    db = SessionLocal()
    try:
        expired_count = expire_stale_jobs(db, max_age_days=max_age_days)
        db.commit()
        return {"expired": expired_count}
    finally:
        db.close()


@celery_app.task(name="careerpilot.send_notification_email")
def send_notification_email(
    email: str, title: str, message: str, event_type: str
) -> dict[str, str]:
    """Dispatch an automated event notification email to the candidate."""
    logger.info(
        "Notification email dispatched to %s [%s]: %s (%s)",
        email,
        event_type,
        title,
        len(message),
    )
    return {"status": "sent", "email": email, "event_type": event_type}


@celery_app.task(name="careerpilot.run_automation_sweep")
def run_automation_sweep_task() -> dict[str, int]:
    """Scheduled worker task to evaluate job matches, deadlines, interviews, and follow-ups."""
    db = SessionLocal()
    try:
        return run_automation_sweep(db)
    finally:
        db.close()


@celery_app.task(name="careerpilot.run_follow_up_sweep")
def run_follow_up_sweep_task() -> dict[str, int]:
    """Scheduled worker task to generate follow-up drafts on non-responsive recruiter outreach."""
    db = SessionLocal()
    try:
        counts = evaluate_non_response_follow_ups(db)
        db.commit()
        return counts
    finally:
        db.close()
