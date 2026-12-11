import logging

from celery import Celery

from app.core.config import get_settings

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
