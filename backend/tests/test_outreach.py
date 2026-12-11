import uuid

from app.models.admin import AuditLog
from app.services.gmail_service import GmailOAuthResult, get_gmail_oauth_service
from app.services.recruiter_discovery import is_authorized_source_url


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register_candidate(client, email: str) -> str:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
            "full_name": "Outreach Candidate",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]

    prof = client.put(
        "/api/v1/profile",
        headers=_auth_header(token),
        json={
            "full_name": "Outreach Candidate",
            "current_job_title": "Senior Backend Engineer",
            "technical_skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
            "employment_history": [
                {
                    "company": "Acme Corp",
                    "title": "Backend Engineer",
                    "start_date": "2021-01",
                    "is_current": True,
                    "description": "Built Python and FastAPI microservices.",
                }
            ],
            "workplace_preference": "remote",
        },
    )
    assert prof.status_code == 200
    return token


def test_recruiter_discovery_authorized_sources_and_policy(client):
    assert is_authorized_source_url("https://www.linkedin.com/in/example") is False
    assert is_authorized_source_url("https://glassdoor.com/Overview/test") is False
    assert is_authorized_source_url("https://novapay.example.com/team/maya") is True
    assert is_authorized_source_url("https://directory.careerpilot.ai/companies/novapay") is True

    token = _register_candidate(client, "recruiter.discover@example.com")

    jobs_res = client.get("/api/v1/jobs")
    assert jobs_res.status_code == 200
    job = jobs_res.json()["items"][0]

    discover_res = client.post(
        "/api/v1/outreach/recruiters/discover",
        headers=_auth_header(token),
        json={"job_posting_id": job["id"]},
    )
    assert discover_res.status_code == 200
    recruiters = discover_res.json()
    assert len(recruiters) >= 1
    first = recruiters[0]
    assert first["is_verified"] is True
    assert first["full_name"]
    assert first["designation"]
    assert first["department"]
    assert first["profile_url"]
    assert is_authorized_source_url(first["profile_url"]) is True

    list_res = client.get(
        "/api/v1/outreach/recruiters",
        params={"company": job["company"]},
        headers=_auth_header(token),
    )
    assert list_res.status_code == 200
    assert len(list_res.json()) >= 1


def test_gmail_oauth_draft_approval_and_attachment_dispatch(client, db_session):
    sent_calls: list[dict] = []

    class FakeGmailService:
        def build_authorization_url(self, redirect_uri=None):
            return (
                "https://accounts.google.com/o/oauth2/v2/auth?scope=gmail.send",
                redirect_uri or "http://localhost:3000/outreach",
                True,
            )

        def exchange_code(self, code: str, redirect_uri=None):
            assert code == "valid-gmail-code"
            return GmailOAuthResult(
                sub="google-gmail-sub-1",
                email="candidate.gmail@gmail.com",
                access_token="ya29.fake-gmail-token",
                refresh_token="1//fake-refresh",
                scopes=["openid", "email", "https://www.googleapis.com/auth/gmail.send"],
            )

        def send_message(self, **kwargs):
            sent_calls.append(kwargs)
            return "gmail-msg-12345"

    client.app.dependency_overrides[get_gmail_oauth_service] = lambda: FakeGmailService()
    try:
        token = _register_candidate(client, "gmail.outreach@example.com")

        # Select a job and generate a tailored resume to attach
        job = client.get("/api/v1/jobs").json()["items"][0]
        tailor_res = client.post(
            "/api/v1/resumes/tailor",
            headers=_auth_header(token),
            json={"job_posting_id": job["id"], "template_id": "classic_ats"},
        )
        assert tailor_res.status_code == 201
        tailored_id = tailor_res.json()["id"]

        # Discover recruiter for the job
        rec_res = client.post(
            "/api/v1/outreach/recruiters/discover",
            headers=_auth_header(token),
            json={"job_posting_id": job["id"]},
        )
        assert rec_res.status_code == 200
        recruiter = rec_res.json()[0]

        # Create draft (must remain in draft state and NOT send)
        draft_res = client.post(
            "/api/v1/outreach/emails/draft",
            headers=_auth_header(token),
            json={
                "recruiter_id": recruiter["id"],
                "job_posting_id": job["id"],
                "tailored_resume_id": tailored_id,
                "attachment_format": "pdf",
            },
        )
        assert draft_res.status_code == 201
        draft = draft_res.json()
        assert draft["status"] == "draft"
        assert draft["sent_at"] is None
        assert len(sent_calls) == 0

        # Edit draft before approval
        patch_res = client.patch(
            f"/api/v1/outreach/emails/{draft['id']}",
            headers=_auth_header(token),
            json={"subject": f"Updated Intro: {job['job_title']}"},
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["subject"] == f"Updated Intro: {job['job_title']}"

        # Approving without Gmail connected must fail
        no_gmail = client.post(
            f"/api/v1/outreach/emails/{draft['id']}/approve",
            headers=_auth_header(token),
            json={"approved": True},
        )
        assert no_gmail.status_code == 400

        # Connect Gmail OAuth
        connect_res = client.post(
            "/api/v1/outreach/gmail/connect",
            headers=_auth_header(token),
            json={"code": "valid-gmail-code"},
        )
        assert connect_res.status_code == 200
        assert connect_res.json()["connected"] is True
        assert connect_res.json()["email"] == "candidate.gmail@gmail.com"

        # Explicit approval=false must fail
        not_approved = client.post(
            f"/api/v1/outreach/emails/{draft['id']}/approve",
            headers=_auth_header(token),
            json={"approved": False},
        )
        assert not_approved.status_code == 400
        assert len(sent_calls) == 0

        # Explicit approval=true dispatches via Gmail API with PDF attachment & logs audit action
        approve_res = client.post(
            f"/api/v1/outreach/emails/{draft['id']}/approve",
            headers=_auth_header(token),
            json={"approved": True},
        )
        assert approve_res.status_code == 200
        approved_draft = approve_res.json()
        assert approved_draft["status"] == "approved_sent"
        assert approved_draft["gmail_message_id"] == "gmail-msg-12345"
        assert approved_draft["approved_at"] is not None
        assert approved_draft["sent_at"] is not None

        assert len(sent_calls) == 1
        assert sent_calls[0]["sender_email"] == "candidate.gmail@gmail.com"
        assert sent_calls[0]["attachment_filename"] == "tailored-resume.pdf"
        assert sent_calls[0]["attachment_bytes"].startswith(b"%PDF")

        audit_entry = (
            db_session.query(AuditLog)
            .filter(
                AuditLog.action == "outreach.email_sent",
                AuditLog.resource_id == uuid.UUID(draft["id"]),
            )
            .first()
        )
        assert audit_entry is not None

        # Disconnect Gmail
        disc_res = client.delete(
            "/api/v1/outreach/gmail/disconnect",
            headers=_auth_header(token),
        )
        assert disc_res.status_code == 200
        assert disc_res.json()["connected"] is False
    finally:
        client.app.dependency_overrides.pop(get_gmail_oauth_service, None)


def test_linkedin_outreach_generation_character_limits_and_copy_tracking(client):
    token = _register_candidate(client, "linkedin.outreach@example.com")
    job = client.get("/api/v1/jobs").json()["items"][0]

    rec_res = client.post(
        "/api/v1/outreach/recruiters/discover",
        headers=_auth_header(token),
        json={"job_posting_id": job["id"]},
    )
    assert rec_res.status_code == 200
    recruiter = rec_res.json()[0]

    gen_res = client.post(
        "/api/v1/outreach/linkedin/generate",
        headers=_auth_header(token),
        json={"recruiter_id": recruiter["id"], "job_posting_id": job["id"]},
    )
    assert gen_res.status_code == 201
    draft = gen_res.json()
    assert 0 < len(draft["connection_note"]) <= 300
    assert draft["connection_note_length"] == len(draft["connection_note"])
    assert 0 < len(draft["follow_up_message"]) <= 1500
    assert draft["follow_up_length"] == len(draft["follow_up_message"])
    assert job["company"] in draft["follow_up_message"]

    copy_res = client.post(
        f"/api/v1/outreach/linkedin/{draft['id']}/copied",
        headers=_auth_header(token),
    )
    assert copy_res.status_code == 200
    assert copy_res.json()["copied_count"] == 1
