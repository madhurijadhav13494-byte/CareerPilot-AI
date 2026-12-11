from datetime import datetime, timedelta, timezone

from app.core.config import get_settings
from app.models.job import JobPosting
from app.services.job_ingestion import (
    compute_dedup_key,
    expire_stale_jobs,
    normalize_provider_payload,
)


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _login(client, email: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return resp.json()["access_token"]


def test_multi_provider_normalization_and_deduplication(db_session):
    assert compute_dedup_key("Acme Cloud Inc.", "Senior Backend Engineer") == compute_dedup_key(
        "Acme Cloud", "Senior Backend Engineer"
    )

    jobs = db_session.query(JobPosting).all()
    active_jobs = [j for j in jobs if j.is_active]
    inactive_jobs = [j for j in jobs if not j.is_active]

    # Built-in seed has 8 raw postings: 1 cross-provider duplicate (Acme Cloud) + 1 expired
    assert len(active_jobs) == 6
    assert len(inactive_jobs) == 1
    assert inactive_jobs[0].job_title == "Legacy Systems Analyst"

    providers = {j.source_provider for j in active_jobs}
    assert {"adzuna", "greenhouse", "lever", "authorized_feed"}.issubset(providers)

    for job in active_jobs:
        assert job.job_title
        assert job.company
        assert job.description
        assert isinstance(job.requirements, list)
        assert job.posting_date is not None
        assert job.original_application_url.startswith("https://")


def test_normalize_provider_payload_formats():
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    lever_items = normalize_provider_payload(
        "lever",
        [
            {
                "id": "lev-test-1",
                "text": "Senior Data Engineer",
                "company": "DataFlow",
                "categories": {"location": "Seattle, WA", "level": "senior"},
                "workplaceType": "hybrid",
                "descriptionPlain": "Build streaming ETL pipelines.\n- 5+ years Python and SQL",
                "createdAt": now_ms,
                "hostedUrl": "https://jobs.lever.co/dataflow/lev-test-1",
            }
        ],
    )
    assert len(lever_items) == 1
    assert lever_items[0].job_title == "Senior Data Engineer"
    assert lever_items[0].workplace_type == "hybrid"
    assert lever_items[0].experience_level == "senior"
    assert lever_items[0].original_application_url == "https://jobs.lever.co/dataflow/lev-test-1"


def test_job_search_filters_and_excludes_inactive(client):
    resp = client.get("/api/v1/jobs")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 6
    titles = {item["job_title"] for item in data["items"]}
    assert "Legacy Systems Analyst" not in titles

    # Filter by workplace_type=remote
    remote_resp = client.get("/api/v1/jobs?workplace_type=remote")
    assert remote_resp.status_code == 200
    assert all(item["workplace_type"] == "remote" for item in remote_resp.json()["items"])

    # Filter by salary_min and experience_level
    lead_resp = client.get("/api/v1/jobs?experience_level=lead&salary_min=180000")
    assert lead_resp.status_code == 200
    lead_titles = {item["job_title"] for item in lead_resp.json()["items"]}
    assert "Staff AI Platform Engineer" in lead_titles
    assert "Lead DevOps & SRE Engineer" in lead_titles

    # Filter by location and role
    austin_resp = client.get("/api/v1/jobs?location=Austin&role=Junior")
    assert austin_resp.status_code == 200
    assert austin_resp.json()["total"] == 1
    job_id = austin_resp.json()["items"][0]["id"]

    # Detail endpoint
    detail_resp = client.get(f"/api/v1/jobs/{job_id}")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["company"] == "LaunchPad Labs"


def test_admin_ingestion_endpoint_and_rbac(client):
    # Candidate cannot trigger ingestion
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "jobcandidate@example.com",
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
            "full_name": "Job Candidate",
        },
    )
    cand_token = reg.json()["access_token"]
    forbidden_resp = client.post(
        "/api/v1/admin/jobs/ingest",
        headers=_auth_header(cand_token),
        json={},
    )
    assert forbidden_resp.status_code == 403

    # Admin can trigger ingestion with custom authorized feed items
    settings = get_settings()
    admin_token = _login(client, settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD)

    ingest_resp = client.post(
        "/api/v1/admin/jobs/ingest",
        headers=_auth_header(admin_token),
        json={
            "providers": ["authorized_feed"],
            "authorized_feed_items": [
                {
                    "external_id": "auth-new-1",
                    "job_title": "Principal Security Architect",
                    "company": "Fortress AI",
                    "location": "Remote",
                    "workplace_type": "remote",
                    "experience_level": "lead",
                    "salary_min": 210000,
                    "salary_max": 250000,
                    "description": "Lead cloud security architecture.",
                    "requirements": ["10+ years security engineering"],
                    "posting_date": datetime.now(timezone.utc).isoformat(),
                    "original_application_url": "https://fortress.example.com/jobs/1",
                },
                {
                    "external_id": "auth-dup-1",
                    "job_title": "Senior Backend Engineer",
                    "company": "Acme Cloud",  # Duplicate of existing active job
                    "location": "New York, NY",
                    "description": "Duplicate listing",
                    "posting_date": datetime.now(timezone.utc).isoformat(),
                    "original_application_url": "https://acme.example.com/dup",
                },
            ],
        },
    )
    assert ingest_resp.status_code == 200
    summary = ingest_resp.json()
    assert summary["total_created"] == 1
    assert summary["total_deduplicated"] == 1

    runs_resp = client.get(
        "/api/v1/admin/jobs/ingestion-runs",
        headers=_auth_header(admin_token),
    )
    assert runs_resp.status_code == 200
    assert len(runs_resp.json()) >= 1


def test_expire_stale_jobs(db_session):
    now = datetime.now(timezone.utc)
    stale_job = JobPosting(
        external_id="stale-999",
        source_provider="authorized_feed",
        dedup_key="stale co::old role",
        job_title="Old Role",
        company="Stale Co",
        location="Remote",
        workplace_type="remote",
        experience_level="mid",
        description="Stale posting",
        requirements=[],
        posting_date=now - timedelta(days=40),
        original_application_url="https://stale.example.com/jobs/999",
        is_active=True,
    )
    db_session.add(stale_job)
    db_session.commit()

    expired_count = expire_stale_jobs(db_session, now=now, max_age_days=30)
    db_session.commit()
    db_session.refresh(stale_job)

    assert expired_count >= 1
    assert stale_job.is_active is False
