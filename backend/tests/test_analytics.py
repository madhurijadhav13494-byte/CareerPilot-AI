import uuid
from datetime import datetime, timedelta, timezone

from app.models.job import JobPosting
from app.models.outreach import (
    LinkedInOutreachDraft,
    OutreachEmailDraft,
    OutreachEmailStatus,
    RecruiterContact,
)


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register_candidate(client, email: str) -> str:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
            "full_name": "Analytics Candidate",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]

    prof = client.put(
        "/api/v1/profile",
        headers=_auth_header(token),
        json={
            "full_name": "Analytics Candidate",
            "current_job_title": "Senior Backend Engineer",
            "target_roles": ["Senior Backend Engineer", "Platform Engineer"],
            "technical_skills": ["Python", "FastAPI", "PostgreSQL"],
            "workplace_preference": "remote",
        },
    )
    assert prof.status_code == 200
    return token


def test_analytics_requires_authentication(client):
    res = client.get("/api/v1/analytics/dashboard")
    assert res.status_code == 401


def test_analytics_pipeline_outreach_source_efficacy_and_recommendations(client, db_session):
    token = _register_candidate(client, "analytics.user@example.com")
    other_token = _register_candidate(client, "analytics.other@example.com")

    me_res = client.get("/api/v1/auth/me", headers=_auth_header(token))
    assert me_res.status_code == 200
    user_id = me_res.json()["id"]

    jobs_res = client.get("/api/v1/jobs")
    assert jobs_res.status_code == 200
    jobs = jobs_res.json()["items"]
    assert len(jobs) >= 2

    # Ensure we have jobs from at least two distinct providers
    job_1 = jobs[0]
    job_2 = jobs[1]

    # Create 2 applications for main candidate:
    # App 1 -> Applied -> Interview Scheduled
    app1 = client.post(
        "/api/v1/applications",
        headers=_auth_header(token),
        json={"job_posting_id": job_1["id"], "status": "Saved"},
    )
    assert app1.status_code == 201
    app1_id = app1.json()["id"]

    assert (
        client.patch(
            f"/api/v1/applications/{app1_id}/status",
            headers=_auth_header(token),
            json={"status": "Applied"},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/applications/{app1_id}/status",
            headers=_auth_header(token),
            json={"status": "Interview Scheduled"},
        ).status_code
        == 200
    )

    # App 2 -> Applied only
    app2 = client.post(
        "/api/v1/applications",
        headers=_auth_header(token),
        json={"job_posting_id": job_2["id"], "status": "Applied"},
    )
    assert app2.status_code == 201

    # Other candidate creates an Offer Received application (must be isolated)
    if len(jobs) >= 3:
        other_app = client.post(
            "/api/v1/applications",
            headers=_auth_header(other_token),
            json={"job_posting_id": jobs[2]["id"], "status": "Offer Received"},
        )
        assert other_app.status_code == 201

    # Add outreach records (2 sent emails, 1 with reply detected, 1 copied LinkedIn draft)
    recruiter = RecruiterContact(
        company=job_1["company"],
        job_posting_id=db_session.query(JobPosting)
        .filter(JobPosting.id == uuid.UUID(job_1["id"]))
        .first()
        .id,
        full_name="Maya Recruiter",
        designation="Technical Recruiter",
        public_email="maya@example.com",
        profile_url="https://directory.careerpilot.ai/maya",
    )
    db_session.add(recruiter)
    db_session.flush()

    now = datetime.now(timezone.utc)
    db_session.add_all(
        [
            OutreachEmailDraft(
                user_id=uuid.UUID(user_id),
                recruiter_id=recruiter.id,
                job_posting_id=uuid.UUID(job_1["id"]),
                recipient_email="maya@example.com",
                recipient_name="Maya Recruiter",
                subject="Application for Backend Role",
                body_text="Hello Maya",
                status=OutreachEmailStatus.APPROVED_SENT.value,
                sent_at=now - timedelta(days=2),
                reply_detected_at=now - timedelta(days=1),
            ),
            OutreachEmailDraft(
                user_id=uuid.UUID(user_id),
                recruiter_id=recruiter.id,
                job_posting_id=uuid.UUID(job_2["id"]),
                recipient_email="recruiter2@example.com",
                recipient_name="Alex Recruiter",
                subject="Follow up",
                body_text="Hello Alex",
                status=OutreachEmailStatus.APPROVED_SENT.value,
                is_follow_up=True,
                sent_at=now - timedelta(days=1),
            ),
            LinkedInOutreachDraft(
                user_id=uuid.UUID(user_id),
                recruiter_id=recruiter.id,
                job_posting_id=uuid.UUID(job_1["id"]),
                connection_note="Hi Maya, would love to connect.",
                follow_up_message="Following up on my application.",
                connection_note_length=32,
                follow_up_length=31,
                copied_count=1,
            ),
        ]
    )
    db_session.commit()

    res = client.get("/api/v1/analytics/dashboard", headers=_auth_header(token))
    assert res.status_code == 200
    data = res.json()

    summary = data["summary"]
    assert summary["total_applications"] == 2
    assert summary["applied_count"] == 2
    assert summary["interview_count"] == 1
    assert summary["offer_count"] == 0
    assert summary["applied_to_interview_rate"] == 50.0
    assert summary["email_sent_count"] == 2
    assert summary["email_reply_count"] == 1
    assert summary["recruiter_response_rate"] == 50.0
    assert summary["total_outreach_sent"] == 3

    funnel = {stage["stage"]: stage for stage in data["pipeline_funnel"]}
    assert funnel["Tracked"]["count"] == 2
    assert funnel["Applied"]["count"] == 2
    assert funnel["Interview"]["count"] == 1

    outreach = data["outreach_metrics"]
    assert outreach["email_sent"] == 2
    assert outreach["email_replied"] == 1
    assert outreach["follow_ups_sent"] == 1
    assert outreach["linkedin_copied"] == 1
    assert outreach["response_rate"] == 50.0
    assert len(outreach["channel_breakdown"]) == 3

    assert len(data["source_efficacy"]) >= 1
    assert len(data["role_performance"]) >= 1
    assert len(data["skill_performance"]) >= 1
    assert len(data["recommendations"]) >= 1

    # Filter by source_provider
    provider_filter = job_1["source_provider"]
    filtered = client.get(
        "/api/v1/analytics/dashboard",
        params={"source_provider": provider_filter, "days": 30},
        headers=_auth_header(token),
    )
    assert filtered.status_code == 200
    filtered_data = filtered.json()
    assert len(filtered_data["source_efficacy"]) == 1
    assert filtered_data["source_efficacy"][0]["source_provider"] == provider_filter
