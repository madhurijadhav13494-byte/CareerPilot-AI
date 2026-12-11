import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.admin import JobProviderConfig
from app.models.job import JobIngestionRun, JobPosting, JobSourceProvider
from app.schemas.job import NormalizedJobData

logger = logging.getLogger(__name__)

_CORP_SUFFIX_RE = re.compile(
    r"\b(inc|incorporated|llc|ltd|limited|corp|corporation|co|gmbh|plc)\b\.?",
    re.IGNORECASE,
)
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _normalize_text(value: str) -> str:
    cleaned = _CORP_SUFFIX_RE.sub("", value.lower())
    return _NON_ALNUM_RE.sub(" ", cleaned).strip()


def compute_dedup_key(company: str, job_title: str) -> str:
    """Compute a canonical deduplication key from company name and job title."""
    return f"{_normalize_text(company)}::{_normalize_text(job_title)}"


def parse_datetime_safe(value: Any, default: datetime | None = None) -> datetime:
    if value is None:
        return default or utc_now()
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, (int, float)):
        # Lever uses epoch milliseconds
        ts = value / 1000.0 if value > 1e12 else float(value)
        return datetime.fromtimestamp(ts, tz=timezone.utc)
    if isinstance(value, str):
        text = value.strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(text)
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    return default or utc_now()


def infer_workplace_type(
    location: str | None = None,
    title: str | None = None,
    description: str | None = None,
    explicit: str | None = None,
) -> str:
    if explicit and explicit.lower() in {"remote", "hybrid", "onsite"}:
        return explicit.lower()
    combined = " ".join(part for part in [location, title, description] if part).lower()
    if "hybrid" in combined:
        return "hybrid"
    if any(tok in combined for tok in ("remote", "anywhere", "work from home", "distributed")):
        return "remote"
    if any(tok in combined for tok in ("on-site", "onsite", "in-office", "in office")):
        return "onsite"
    return "onsite" if location and location.lower() not in {"", "remote"} else "remote"


def infer_experience_level(
    title: str,
    description: str = "",
    explicit: str | None = None,
) -> str:
    if explicit and explicit.lower() in {"entry", "mid", "senior", "lead"}:
        return explicit.lower()
    title_l = title.lower()
    desc_l = description.lower()
    if any(tok in title_l for tok in ("staff", "principal", "lead", "director", "architect")):
        return "lead"
    if any(tok in title_l for tok in ("senior", "sr.", "sr ")):
        return "senior"
    if any(tok in title_l for tok in ("junior", "jr.", "entry", "associate", "intern", "grad")):
        return "entry"
    if "5+ years" in desc_l or "6+ years" in desc_l or "7+ years" in desc_l:
        return "senior"
    return "mid"


def extract_requirements(description: str, explicit_reqs: list[str] | None = None) -> list[str]:
    if explicit_reqs:
        cleaned = [str(r).strip() for r in explicit_reqs if str(r).strip()]
        if cleaned:
            return cleaned[:12]

    reqs: list[str] = []
    for line in description.splitlines():
        stripped = line.strip().lstrip("-*•").strip()
        if 8 <= len(stripped) <= 180 and any(
            kw in stripped.lower()
            for kw in (
                "experience",
                "proficien",
                "python",
                "typescript",
                "react",
                "sql",
                "aws",
                "docker",
                "kubernetes",
                "degree",
                "api",
                "years",
            )
        ):
            reqs.append(stripped)
            if len(reqs) >= 6:
                break
    return reqs


def normalize_adzuna_job(raw: dict[str, Any]) -> NormalizedJobData:
    company_obj = raw.get("company")
    company = (
        company_obj.get("display_name")
        if isinstance(company_obj, dict)
        else str(company_obj or "Unknown Company")
    )
    loc_obj = raw.get("location")
    location = (
        loc_obj.get("display_name")
        if isinstance(loc_obj, dict)
        else str(loc_obj or "Remote")
    )
    title = str(raw.get("title") or "Untitled Role").strip()
    description = str(raw.get("description") or "").strip()
    posting_date = parse_datetime_safe(raw.get("created") or raw.get("posting_date"))
    expires_at = parse_datetime_safe(raw.get("expires_at")) if raw.get("expires_at") else None

    salary_min = int(raw["salary_min"]) if raw.get("salary_min") is not None else None
    salary_max = int(raw["salary_max"]) if raw.get("salary_max") is not None else None

    return NormalizedJobData(
        external_id=str(raw.get("id") or f"adzuna-{compute_dedup_key(company, title)}"),
        source_provider=JobSourceProvider.ADZUNA.value,
        job_title=title,
        company=company or "Unknown Company",
        location=location or "Remote",
        workplace_type=infer_workplace_type(
            location, title, description, raw.get("workplace_type")
        ),
        experience_level=infer_experience_level(title, description, raw.get("experience_level")),
        salary_min=salary_min,
        salary_max=salary_max,
        salary_currency=str(raw.get("salary_currency") or "USD"),
        description=description,
        requirements=extract_requirements(description, raw.get("requirements")),
        posting_date=posting_date,
        expires_at=expires_at,
        original_application_url=str(
            raw.get("redirect_url") or raw.get("original_application_url") or ""
        ),
        is_expired_in_source=bool(raw.get("is_expired", False)),
        raw_payload=raw,
    )


def normalize_greenhouse_job(
    raw: dict[str, Any], company_name: str = "Greenhouse Partner"
) -> NormalizedJobData:
    loc_obj = raw.get("location")
    location = loc_obj.get("name") if isinstance(loc_obj, dict) else str(loc_obj or "Remote")
    title = str(raw.get("title") or "Untitled Role").strip()
    company = str(raw.get("company") or company_name).strip()
    description = str(raw.get("content") or raw.get("description") or "").strip()
    posting_date = parse_datetime_safe(raw.get("updated_at") or raw.get("first_published"))
    expires_at = parse_datetime_safe(raw.get("expires_at")) if raw.get("expires_at") else None

    return NormalizedJobData(
        external_id=str(raw.get("id") or f"gh-{compute_dedup_key(company, title)}"),
        source_provider=JobSourceProvider.GREENHOUSE.value,
        job_title=title,
        company=company,
        location=location or "Remote",
        workplace_type=infer_workplace_type(
            location, title, description, raw.get("workplace_type")
        ),
        experience_level=infer_experience_level(title, description, raw.get("experience_level")),
        salary_min=int(raw["salary_min"]) if raw.get("salary_min") is not None else None,
        salary_max=int(raw["salary_max"]) if raw.get("salary_max") is not None else None,
        salary_currency=str(raw.get("salary_currency") or "USD"),
        description=description,
        requirements=extract_requirements(description, raw.get("requirements")),
        posting_date=posting_date,
        expires_at=expires_at,
        original_application_url=str(
            raw.get("absolute_url") or raw.get("original_application_url") or ""
        ),
        is_expired_in_source=bool(raw.get("is_expired", False)),
        raw_payload=raw,
    )


def normalize_lever_job(
    raw: dict[str, Any], company_name: str = "Lever Partner"
) -> NormalizedJobData:
    categories = raw.get("categories") if isinstance(raw.get("categories"), dict) else {}
    location = str(categories.get("location") or raw.get("location") or "Remote")
    title = str(raw.get("text") or raw.get("title") or "Untitled Role").strip()
    company = str(raw.get("company") or company_name).strip()
    description = str(raw.get("descriptionPlain") or raw.get("description") or "").strip()
    posting_date = parse_datetime_safe(raw.get("createdAt") or raw.get("posting_date"))
    expires_at = parse_datetime_safe(raw.get("expires_at")) if raw.get("expires_at") else None

    explicit_reqs: list[str] = list(raw.get("requirements") or [])
    if not explicit_reqs and isinstance(raw.get("lists"), list):
        for section in raw["lists"]:
            if isinstance(section, dict) and section.get("content"):
                explicit_reqs.extend(
                    line.strip().lstrip("-*•").strip()
                    for line in str(section["content"]).splitlines()
                    if line.strip()
                )

    return NormalizedJobData(
        external_id=str(raw.get("id") or f"lever-{compute_dedup_key(company, title)}"),
        source_provider=JobSourceProvider.LEVER.value,
        job_title=title,
        company=company,
        location=location,
        workplace_type=infer_workplace_type(
            location,
            title,
            description,
            raw.get("workplaceType") or raw.get("workplace_type"),
        ),
        experience_level=infer_experience_level(
            title, description, categories.get("level") or raw.get("experience_level")
        ),
        salary_min=int(raw["salary_min"]) if raw.get("salary_min") is not None else None,
        salary_max=int(raw["salary_max"]) if raw.get("salary_max") is not None else None,
        salary_currency=str(raw.get("salary_currency") or "USD"),
        description=description,
        requirements=extract_requirements(description, explicit_reqs),
        posting_date=posting_date,
        expires_at=expires_at,
        original_application_url=str(
            raw.get("hostedUrl") or raw.get("applyUrl") or raw.get("original_application_url") or ""
        ),
        is_expired_in_source=bool(raw.get("is_expired", False)),
        raw_payload=raw,
    )


def normalize_authorized_feed_job(raw: dict[str, Any]) -> NormalizedJobData:
    title = str(raw.get("job_title") or raw.get("title") or "Untitled Role").strip()
    company = str(raw.get("company") or "Verified Partner").strip()
    location = str(raw.get("location") or "Remote").strip()
    description = str(raw.get("description") or "").strip()
    posting_date = parse_datetime_safe(raw.get("posting_date") or raw.get("created_at"))
    expires_at = parse_datetime_safe(raw.get("expires_at")) if raw.get("expires_at") else None

    fallback_id = f"feed-{compute_dedup_key(company, title)}"
    return NormalizedJobData(
        external_id=str(raw.get("external_id") or raw.get("id") or fallback_id),
        source_provider=JobSourceProvider.AUTHORIZED_FEED.value,
        job_title=title,
        company=company,
        location=location,
        workplace_type=infer_workplace_type(
            location, title, description, raw.get("workplace_type")
        ),
        experience_level=infer_experience_level(title, description, raw.get("experience_level")),
        salary_min=int(raw["salary_min"]) if raw.get("salary_min") is not None else None,
        salary_max=int(raw["salary_max"]) if raw.get("salary_max") is not None else None,
        salary_currency=str(raw.get("salary_currency") or "USD"),
        description=description,
        requirements=extract_requirements(description, raw.get("requirements")),
        posting_date=posting_date,
        expires_at=expires_at,
        original_application_url=str(
            raw.get("original_application_url") or raw.get("apply_url") or ""
        ),
        is_expired_in_source=bool(raw.get("is_expired", False)),
        raw_payload=raw,
    )


def normalize_provider_payload(
    provider_name: str, items: list[dict[str, Any]], company_name: str | None = None
) -> list[NormalizedJobData]:
    normalized: list[NormalizedJobData] = []
    for item in items:
        if provider_name == JobSourceProvider.ADZUNA.value:
            normalized.append(normalize_adzuna_job(item))
        elif provider_name == JobSourceProvider.GREENHOUSE.value:
            comp = company_name or item.get("company") or "Greenhouse Partner"
            normalized.append(normalize_greenhouse_job(item, comp))
        elif provider_name == JobSourceProvider.LEVER.value:
            normalized.append(
                normalize_lever_job(item, company_name or item.get("company") or "Lever Partner")
            )
        else:
            normalized.append(normalize_authorized_feed_job(item))
    return normalized


def _builtin_provider_payloads(now: datetime) -> dict[str, list[dict[str, Any]]]:
    """Curated baseline provider payloads used when external API keys are not configured."""
    recent = (now - timedelta(days=2)).isoformat()
    older = (now - timedelta(days=5)).isoformat()
    expired_dt = (now - timedelta(days=1)).isoformat()
    future_dt = (now + timedelta(days=25)).isoformat()

    return {
        JobSourceProvider.ADZUNA.value: [
            {
                "id": "adz-1001",
                "title": "Senior Backend Engineer",
                "company": {"display_name": "Acme Cloud Inc."},
                "location": {"display_name": "New York, NY"},
                "workplace_type": "hybrid",
                "salary_min": 145000,
                "salary_max": 185000,
                "description": (
                    "Build scalable distributed APIs with Python, FastAPI, and PostgreSQL.\n"
                    "- 5+ years of Python backend experience\n"
                    "- Strong PostgreSQL and Redis performance tuning\n"
                    "- Experience with Docker and Kubernetes"
                ),
                "created": recent,
                "expires_at": future_dt,
                "redirect_url": "https://careers.acmecloud.example.com/jobs/senior-backend-engineer",
            },
            {
                "id": "adz-1002",
                "title": "Full Stack Engineer (TypeScript & Next.js)",
                "company": {"display_name": "Northstar Fintech"},
                "location": {"display_name": "Remote, US"},
                "workplace_type": "remote",
                "salary_min": 130000,
                "salary_max": 165000,
                "description": (
                    "Design and ship modern financial workflows in TypeScript, "
                    "React, and Next.js.\n"
                    "- 3+ years of TypeScript and React experience\n"
                    "- Experience with REST and GraphQL APIs"
                ),
                "created": older,
                "expires_at": future_dt,
                "redirect_url": "https://northstar.example.com/careers/fullstack-ts",
            },
            {
                "id": "adz-1003-expired",
                "title": "Legacy Systems Analyst",
                "company": {"display_name": "OldCo Logistics"},
                "location": {"display_name": "Chicago, IL"},
                "workplace_type": "onsite",
                "salary_min": 85000,
                "salary_max": 105000,
                "description": "Maintain legacy ERP integrations.",
                "created": (now - timedelta(days=45)).isoformat(),
                "expires_at": expired_dt,
                "redirect_url": "https://oldco.example.com/jobs/legacy-analyst",
            },
        ],
        JobSourceProvider.GREENHOUSE.value: [
            {
                "id": "gh-2001",
                "title": "Senior Backend Engineer",
                "company": "Acme Cloud",  # Intentional cross-provider duplicate of adz-1001
                "location": {"name": "New York, NY (Hybrid)"},
                "workplace_type": "hybrid",
                "salary_min": 150000,
                "salary_max": 185000,
                "content": (
                    "Join Acme Cloud's core platform team building high-throughput "
                    "Python services.\n"
                    "- 5+ years of Python and FastAPI experience\n"
                    "- PostgreSQL schema design and observability"
                ),
                "updated_at": recent,
                "expires_at": future_dt,
                "absolute_url": "https://boards.greenhouse.io/acmecloud/jobs/2001",
            },
            {
                "id": "gh-2002",
                "title": "Staff AI Platform Engineer",
                "company": "VectorScale AI",
                "location": {"name": "San Francisco, CA"},
                "workplace_type": "remote",
                "salary_min": 190000,
                "salary_max": 240000,
                "content": (
                    "Architect LLM evaluation pipelines, vector search, and model routing.\n"
                    "- 7+ years of distributed systems experience\n"
                    "- Deep expertise in Python, pgvector, and Kubernetes"
                ),
                "updated_at": recent,
                "expires_at": future_dt,
                "absolute_url": "https://boards.greenhouse.io/vectorscale/jobs/2002",
            },
        ],
        JobSourceProvider.LEVER.value: [
            {
                "id": "lev-3001",
                "text": "Junior Software Engineer",
                "company": "LaunchPad Labs",
                "categories": {"location": "Austin, TX", "level": "entry"},
                "workplaceType": "onsite",
                "salary_min": 95000,
                "salary_max": 115000,
                "descriptionPlain": (
                    "Collaborate with senior engineers on customer-facing web applications.\n"
                    "- BS in Computer Science or equivalent practical experience\n"
                    "- Familiarity with Python or TypeScript and SQL"
                ),
                "createdAt": int((now - timedelta(days=3)).timestamp() * 1000),
                "expires_at": future_dt,
                "hostedUrl": "https://jobs.lever.co/launchpad/lev-3001",
            },
            {
                "id": "lev-3002",
                "text": "Product Engineer",
                "company": "Canopy Health",
                "categories": {"location": "Boston, MA", "level": "mid"},
                "workplaceType": "hybrid",
                "salary_min": 135000,
                "salary_max": 160000,
                "descriptionPlain": (
                    "Build clinician-friendly scheduling and analytics dashboards.\n"
                    "- 3+ years of React, TypeScript, and Python API experience\n"
                    "- Passion for accessible healthcare software"
                ),
                "createdAt": int((now - timedelta(days=1)).timestamp() * 1000),
                "expires_at": future_dt,
                "hostedUrl": "https://jobs.lever.co/canopyhealth/lev-3002",
            },
        ],
        JobSourceProvider.AUTHORIZED_FEED.value: [
            {
                "external_id": "auth-4001",
                "job_title": "Lead DevOps & SRE Engineer",
                "company": "Aegis Security",
                "location": "Remote",
                "workplace_type": "remote",
                "experience_level": "lead",
                "salary_min": 175000,
                "salary_max": 215000,
                "description": (
                    "Own multi-region Kubernetes infrastructure, CI/CD, and zero-trust security.\n"
                    "- 6+ years of AWS, Terraform, and Kubernetes experience\n"
                    "- Strong observability and incident response background"
                ),
                "requirements": [
                    "6+ years AWS, Terraform, and Kubernetes",
                    "CI/CD automation and security hardening",
                    "PostgreSQL and Redis operations",
                ],
                "posting_date": recent,
                "expires_at": future_dt,
                "original_application_url": "https://aegissecurity.example.com/careers/lead-sre",
            }
        ],
    }


def fetch_provider_jobs(
    provider: JobProviderConfig, now: datetime | None = None
) -> list[NormalizedJobData]:
    """Fetch and normalize jobs from an enabled provider (live HTTP or curated feed)."""
    current_time = now or utc_now()
    settings = get_settings()
    name = provider.provider_name

    if (
        name == JobSourceProvider.ADZUNA.value
        and settings.ADZUNA_APP_ID
        and settings.ADZUNA_APP_KEY
    ):
        try:
            url = f"{provider.base_url.rstrip('/')}/jobs/us/search/1"
            with httpx.Client(timeout=10.0) as client:
                resp = client.get(
                    url,
                    params={
                        "app_id": settings.ADZUNA_APP_ID,
                        "app_key": settings.ADZUNA_APP_KEY,
                        "results_per_page": 25,
                    },
                )
                resp.raise_for_status()
                results = resp.json().get("results", [])
                return normalize_provider_payload(name, results)
        except Exception as exc:
            logger.warning("Adzuna live fetch failed, falling back to baseline: %s", exc)

    if name == JobSourceProvider.GREENHOUSE.value and settings.GREENHOUSE_BOARDS:
        boards = [b.strip() for b in settings.GREENHOUSE_BOARDS.split(",") if b.strip()]
        all_jobs: list[NormalizedJobData] = []
        with httpx.Client(timeout=10.0) as client:
            for board in boards:
                try:
                    url = f"{provider.base_url.rstrip('/')}/boards/{board}/jobs?content=true"
                    resp = client.get(url)
                    resp.raise_for_status()
                    items = resp.json().get("jobs", [])
                    all_jobs.extend(
                        normalize_provider_payload(name, items, company_name=board.title())
                    )
                except Exception as exc:
                    logger.warning("Greenhouse board %s fetch failed: %s", board, exc)
        if all_jobs:
            return all_jobs

    if name == JobSourceProvider.LEVER.value and settings.LEVER_COMPANIES:
        companies = [c.strip() for c in settings.LEVER_COMPANIES.split(",") if c.strip()]
        all_jobs = []
        with httpx.Client(timeout=10.0) as client:
            for comp in companies:
                try:
                    url = f"{provider.base_url.rstrip('/')}/postings/{comp}?mode=json"
                    resp = client.get(url)
                    resp.raise_for_status()
                    items = resp.json() if isinstance(resp.json(), list) else []
                    all_jobs.extend(
                        normalize_provider_payload(name, items, company_name=comp.title())
                    )
                except Exception as exc:
                    logger.warning("Lever company %s fetch failed: %s", comp, exc)
        if all_jobs:
            return all_jobs

    builtin = _builtin_provider_payloads(current_time).get(name, [])
    return normalize_provider_payload(name, builtin)


def expire_stale_jobs(db: Session, now: datetime | None = None, max_age_days: int = 30) -> int:
    """Mark expired or stale job listings as inactive."""
    current_time = now or utc_now()
    cutoff = current_time - timedelta(days=max_age_days)

    active_jobs = db.query(JobPosting).filter(JobPosting.is_active.is_(True)).all()
    expired_count = 0
    for job in active_jobs:
        expires_at = (
            job.expires_at.replace(tzinfo=timezone.utc)
            if job.expires_at and job.expires_at.tzinfo is None
            else job.expires_at
        )
        posting_date = (
            job.posting_date.replace(tzinfo=timezone.utc)
            if job.posting_date.tzinfo is None
            else job.posting_date
        )
        if (expires_at is not None and expires_at <= current_time) or posting_date < cutoff:
            job.is_active = False
            expired_count += 1

    db.flush()
    return expired_count


def ingest_normalized_jobs(
    db: Session,
    jobs: list[NormalizedJobData],
    now: datetime | None = None,
) -> tuple[int, int, int]:
    """Persist normalized jobs with cross-provider deduplication and expiration checks."""
    current_time = now or utc_now()
    created_count = 0
    deduplicated_count = 0
    expired_count = 0

    for item in jobs:
        if not item.original_application_url:
            continue

        dedup_key = compute_dedup_key(item.company, item.job_title)
        is_expired = item.is_expired_in_source or (
            item.expires_at is not None and item.expires_at <= current_time
        )

        # 1. Exact provider + external_id match (idempotent re-sync)
        existing_exact = (
            db.query(JobPosting)
            .filter(
                JobPosting.source_provider == item.source_provider,
                JobPosting.external_id == item.external_id,
            )
            .first()
        )
        if existing_exact:
            existing_exact.last_seen_at = current_time
            existing_exact.description = item.description or existing_exact.description
            existing_exact.requirements = item.requirements or existing_exact.requirements
            if item.salary_min is not None:
                existing_exact.salary_min = item.salary_min
            if item.salary_max is not None:
                existing_exact.salary_max = item.salary_max
            if item.expires_at is not None:
                existing_exact.expires_at = item.expires_at
            if is_expired and existing_exact.is_active:
                existing_exact.is_active = False
                expired_count += 1
            elif not is_expired:
                deduplicated_count += 1
            continue

        # 2. Cross-provider deduplication by canonical (company, job_title)
        if not is_expired:
            existing_dup = (
                db.query(JobPosting)
                .filter(
                    JobPosting.dedup_key == dedup_key,
                    JobPosting.is_active.is_(True),
                )
                .first()
            )
            if existing_dup:
                existing_dup.last_seen_at = current_time
                if existing_dup.salary_min is None and item.salary_min is not None:
                    existing_dup.salary_min = item.salary_min
                if existing_dup.salary_max is None and item.salary_max is not None:
                    existing_dup.salary_max = item.salary_max
                if not existing_dup.requirements and item.requirements:
                    existing_dup.requirements = item.requirements
                deduplicated_count += 1
                continue

        # 3. Insert new normalized job record
        posting = JobPosting(
            external_id=item.external_id,
            source_provider=item.source_provider,
            dedup_key=dedup_key,
            job_title=item.job_title,
            company=item.company,
            location=item.location,
            workplace_type=item.workplace_type,
            experience_level=item.experience_level,
            salary_min=item.salary_min,
            salary_max=item.salary_max,
            salary_currency=item.salary_currency,
            description=item.description,
            requirements=item.requirements,
            posting_date=item.posting_date,
            expires_at=item.expires_at,
            original_application_url=item.original_application_url,
            is_active=not is_expired,
            raw_payload=item.raw_payload,
            last_seen_at=current_time,
        )
        db.add(posting)
        db.flush()
        if is_expired:
            expired_count += 1
        else:
            created_count += 1

    return created_count, deduplicated_count, expired_count


def run_ingestion_pipeline(
    db: Session,
    providers: list[str] | None = None,
    authorized_feed_items: list[dict[str, Any]] | None = None,
    now: datetime | None = None,
) -> list[JobIngestionRun]:
    """Execute ingestion across enabled job providers, deduplicate, and expire stale listings."""
    current_time = now or utc_now()
    query = db.query(JobProviderConfig).filter(JobProviderConfig.is_enabled.is_(True))
    if providers:
        query = query.filter(JobProviderConfig.provider_name.in_(providers))
    enabled_providers = query.order_by(JobProviderConfig.provider_name.asc()).all()

    runs: list[JobIngestionRun] = []

    for provider in enabled_providers:
        run = JobIngestionRun(
            provider_name=provider.provider_name,
            status="running",
            started_at=current_time,
        )
        db.add(run)
        db.flush()
        try:
            if (
                provider.provider_name == JobSourceProvider.AUTHORIZED_FEED.value
                and authorized_feed_items
            ):
                normalized = normalize_provider_payload(
                    JobSourceProvider.AUTHORIZED_FEED.value, authorized_feed_items
                )
            else:
                normalized = fetch_provider_jobs(provider, now=current_time)

            created, deduped, expired_in_batch = ingest_normalized_jobs(
                db, normalized, now=current_time
            )
            run.fetched_count = len(normalized)
            run.created_count = created
            run.deduplicated_count = deduped
            run.expired_count = expired_in_batch
            run.status = "completed"
            run.completed_at = utc_now()
        except Exception as exc:
            logger.exception("Ingestion failed for provider %s", provider.provider_name)
            run.status = "failed"
            run.error_message = str(exc)
            run.completed_at = utc_now()
        runs.append(run)

    # If custom authorized feed items were supplied without an enabled config row, still ingest them
    if authorized_feed_items and not any(
        r.provider_name == JobSourceProvider.AUTHORIZED_FEED.value for r in runs
    ):
        run = JobIngestionRun(
            provider_name=JobSourceProvider.AUTHORIZED_FEED.value,
            status="running",
            started_at=current_time,
        )
        db.add(run)
        db.flush()
        normalized = normalize_provider_payload(
            JobSourceProvider.AUTHORIZED_FEED.value, authorized_feed_items
        )
        created, deduped, expired_in_batch = ingest_normalized_jobs(
            db, normalized, now=current_time
        )
        run.fetched_count = len(normalized)
        run.created_count = created
        run.deduplicated_count = deduped
        run.expired_count = expired_in_batch
        run.status = "completed"
        run.completed_at = utc_now()
        runs.append(run)

    stale_expired = expire_stale_jobs(db, now=current_time)
    if stale_expired and runs:
        runs[-1].expired_count += stale_expired

    db.commit()
    for r in runs:
        db.refresh(r)
    return runs
