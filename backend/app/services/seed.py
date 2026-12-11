from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.models.admin import AIProviderConfig, JobProviderConfig, SystemConfig
from app.models.job import JobPosting
from app.models.outreach import RecruiterContact
from app.models.profile import CandidateProfile
from app.models.user import AccountStatus, User, UserRole
from app.services.job_ingestion import run_ingestion_pipeline
from app.services.recruiter_discovery import RecruiterDiscoveryService


def seed_initial_data(db: Session) -> None:
    """Idempotently seed the Platform Administrator and baseline admin configs."""
    settings = get_settings()

    admin = db.query(User).filter(User.email == settings.SEED_ADMIN_EMAIL).first()
    if not admin:
        admin = User(
            email=settings.SEED_ADMIN_EMAIL,
            password_hash=hash_password(settings.SEED_ADMIN_PASSWORD),
            full_name="Platform Administrator",
            role=UserRole.PLATFORM_ADMIN.value,
            account_status=AccountStatus.ACTIVE.value,
            is_email_verified=True,
        )
        db.add(admin)
        db.flush()
        db.add(CandidateProfile(user_id=admin.id, full_name=admin.full_name))

    default_ai_providers = [
        ("openai", "gpt-4o-mini", True, True, 1),
        ("anthropic", "claude-3-5-sonnet-latest", True, False, 2),
        ("gemini", "gemini-2.0-flash", True, False, 3),
    ]
    for provider_name, model_name, is_enabled, is_default, priority in default_ai_providers:
        exists = (
            db.query(AIProviderConfig)
            .filter(AIProviderConfig.provider_name == provider_name)
            .first()
        )
        if not exists:
            db.add(
                AIProviderConfig(
                    provider_name=provider_name,
                    model_name=model_name,
                    is_enabled=is_enabled,
                    is_default=is_default,
                    priority=priority,
                )
            )

    default_job_providers = [
        ("adzuna", "https://api.adzuna.com/v1/api", True, 60),
        ("greenhouse", "https://boards-api.greenhouse.io/v1", True, 120),
        ("lever", "https://api.lever.co/v0", True, 120),
        ("authorized_feed", "https://feeds.careerpilot.ai/v1/jobs", True, 60),
    ]
    for provider_name, base_url, is_enabled, interval in default_job_providers:
        exists = (
            db.query(JobProviderConfig)
            .filter(JobProviderConfig.provider_name == provider_name)
            .first()
        )
        if not exists:
            db.add(
                JobProviderConfig(
                    provider_name=provider_name,
                    base_url=base_url,
                    is_enabled=is_enabled,
                    sync_interval_minutes=interval,
                )
            )

    default_configs = [
        (
            "auth.token_policy",
            {"access_token_minutes": 15, "refresh_token_days": 7},
            "JWT access and refresh token lifetimes",
        ),
        (
            "approval.mode",
            {"require_explicit_approval": True},
            "Approval-first execution guardrail for external actions",
        ),
    ]
    for key, value, description in default_configs:
        exists = db.query(SystemConfig).filter(SystemConfig.key == key).first()
        if not exists:
            db.add(SystemConfig(key=key, value=value, description=description))

    db.commit()

    if db.query(JobPosting).count() == 0:
        run_ingestion_pipeline(db)

    if db.query(RecruiterContact).count() == 0:
        discovery = RecruiterDiscoveryService()
        for company in ("NovaPay", "CloudScale", "FinEdge", "QuantumData"):
            discovery.discover(db, company=company)
        db.commit()
