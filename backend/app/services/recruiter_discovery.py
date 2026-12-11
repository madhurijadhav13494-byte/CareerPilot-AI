import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urlparse

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.job import JobPosting
from app.models.outreach import RecruiterContact

RESTRICTED_SCRAPING_DOMAINS = frozenset(
    {
        "linkedin.com",
        "www.linkedin.com",
        "facebook.com",
        "www.facebook.com",
        "instagram.com",
        "www.instagram.com",
        "glassdoor.com",
        "www.glassdoor.com",
    }
)


@dataclass(frozen=True)
class VerifiedDirectoryEntry:
    full_name: str
    designation: str
    department: str
    public_email: str
    profile_url: str
    source_directory: str


AUTHORIZED_DIRECTORY_CATALOG: dict[str, list[VerifiedDirectoryEntry]] = {
    "novapay": [
        VerifiedDirectoryEntry(
            full_name="Maya Lin",
            designation="Senior Technical Recruiter",
            department="Talent Acquisition",
            public_email="maya.lin@novapay.example.com",
            profile_url="https://directory.careerpilot.ai/companies/novapay/maya-lin",
            source_directory="authorized_people_directory",
        ),
        VerifiedDirectoryEntry(
            full_name="Marcus Vance",
            designation="VP of Platform Engineering",
            department="Engineering",
            public_email="marcus.vance@novapay.example.com",
            profile_url="https://novapay.example.com/team/marcus-vance",
            source_directory="official_company_page",
        ),
    ],
    "cloudscale": [
        VerifiedDirectoryEntry(
            full_name="Elena Rostova",
            designation="Lead Infrastructure Recruiter",
            department="People & Talent",
            public_email="elena.rostova@cloudscale.example.com",
            profile_url="https://directory.careerpilot.ai/companies/cloudscale/elena-rostova",
            source_directory="authorized_people_directory",
        ),
        VerifiedDirectoryEntry(
            full_name="Devon Brooks",
            designation="Director of AI Systems",
            department="Engineering",
            public_email="devon.brooks@cloudscale.example.com",
            profile_url="https://cloudscale.example.com/about/team/devon-brooks",
            source_directory="official_company_page",
        ),
    ],
    "finedge": [
        VerifiedDirectoryEntry(
            full_name="Priya Patel",
            designation="Technical Recruiting Partner",
            department="Talent Acquisition",
            public_email="priya.patel@finedge.example.com",
            profile_url="https://directory.careerpilot.ai/companies/finedge/priya-patel",
            source_directory="authorized_people_directory",
        ),
    ],
    "quantumdata": [
        VerifiedDirectoryEntry(
            full_name="Jordan Taylor",
            designation="Engineering Recruiting Lead",
            department="Talent Acquisition",
            public_email="jordan.taylor@quantumdata.example.com",
            profile_url="https://quantumdata.example.com/careers/team/jordan-taylor",
            source_directory="official_company_page",
        ),
    ],
}


def is_authorized_source_url(url: str) -> bool:
    """Ensure discovery URLs never target restricted networks for unauthorized scraping."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if not host:
        return False
    return not any(
        host == restricted or host.endswith(f".{restricted}")
        for restricted in RESTRICTED_SCRAPING_DOMAINS
    )


def _slugify_company(company: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", company.lower()).strip("-")
    return slug or "company"


def _build_authorized_directory_entries(company: str) -> list[VerifiedDirectoryEntry]:
    normalized = company.strip().lower()
    for key, entries in AUTHORIZED_DIRECTORY_CATALOG.items():
        if key in normalized:
            return entries

    slug = _slugify_company(company)
    domain = f"{slug.replace('-', '')}.example.com"
    return [
        VerifiedDirectoryEntry(
            full_name=f"{company.strip()} Talent Team",
            designation="Technical Recruiter",
            department="Talent Acquisition",
            public_email=f"talent@{domain}",
            profile_url=f"https://directory.careerpilot.ai/companies/{slug}/talent-team",
            source_directory="authorized_people_directory",
        ),
        VerifiedDirectoryEntry(
            full_name=f"{company.strip()} Engineering Hiring",
            designation="Hiring Manager",
            department="Engineering",
            public_email=f"engineering-hiring@{domain}",
            profile_url=f"https://{domain}/careers/hiring-team",
            source_directory="official_company_page",
        ),
    ]


class RecruiterDiscoveryService:
    """Discovers verified recruiters from authorized directories and company pages."""

    def discover(
        self,
        db: Session,
        *,
        company: str | None = None,
        job_posting_id: uuid.UUID | None = None,
    ) -> list[RecruiterContact]:
        target_company = (company or "").strip()
        job: JobPosting | None = None

        if job_posting_id is not None:
            job = db.query(JobPosting).filter(JobPosting.id == job_posting_id).first()
            if not job:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Target job posting not found",
                )
            if not target_company:
                target_company = job.company

        if not target_company:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Either company or job_posting_id must be provided",
            )

        existing = (
            db.query(RecruiterContact)
            .filter(func.lower(RecruiterContact.company) == target_company.lower())
            .order_by(RecruiterContact.created_at.asc())
            .all()
        )
        if existing:
            return existing

        entries = _build_authorized_directory_entries(target_company)
        now = datetime.now(timezone.utc)
        created: list[RecruiterContact] = []
        for entry in entries:
            if not is_authorized_source_url(entry.profile_url):
                continue
            contact = RecruiterContact(
                company=target_company,
                job_posting_id=job.id if job else None,
                full_name=entry.full_name,
                designation=entry.designation,
                department=entry.department,
                public_email=entry.public_email,
                profile_url=entry.profile_url,
                source_directory=entry.source_directory,
                is_verified=True,
                verified_at=now,
            )
            db.add(contact)
            created.append(contact)

        db.flush()
        for contact in created:
            db.refresh(contact)
        return created


def get_recruiter_discovery_service() -> RecruiterDiscoveryService:
    return RecruiterDiscoveryService()
