from datetime import datetime, timedelta, timezone

from app.models.outreach import OutreachEmailDraft, OutreachEmailStatus
from app.services.automation import (
    business_days_elapsed,
    evaluate_non_response_follow_ups,
)
from app.services.gmail_service import GmailOAuthResult, get_gmail_oauth_service


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register_candidate(client, email: str) -> str:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
            "full_name": "Automation Candidate",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]

    prof = client.put(
        "/api/v1/profile",
        headers=_auth_header(token),
        json={
            "full_name": "Automation Candidate",
            "current_job_title": "Senior Backend Engineer",
            "technical_skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
            "employment_history": [
                {
                    "company": "Acme Corp",
                    "title": "Senior Backend Engineer",
                    "start_date": "2020-01",
                    "is_current": True,
                    "description": "Built Python, FastAPI, PostgreSQL, and Docker services.",
                }
            ],
            "workplace_preference": "remote",
        },
    )
    assert prof.status_code == 200
    return token


def test_business_days_elapsed_calculation():
    monday = datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc)  # Monday
    next_monday = datetime(2026, 12, 14, 10, 0, tzinfo=timezone.utc)  # Next Monday
    assert business_days_elapsed(monday, next_monday) == 5

    friday = datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc)  # Friday
    following_monday = datetime(2026, 12, 14, 10, 0, tzinfo=timezone.utc)  # Monday
    assert business_days_elapsed(friday, following_monday) == 1


def test_story_8_1_job_match_deadline_and_interview_notifications(client):
    token = _register_candidate(client, "automation.81@example.com")

    # Lower job match threshold slightly so seeded jobs definitely qualify
    pref_res = client.put(
        "/api/v1/notifications/preferences",
        headers=_auth_header(token),
        json={
            "job_match_min_score": 50,
            "deadline_reminder_hours": 48,
            "interview_reminder_hours": 24,
            "follow_up_business_days": 5,
            "in_app_enabled": True,
            "email_enabled": True,
        },
    )
    assert pref_res.status_code == 200
    assert pref_res.json()["job_match_min_score"] == 50

    jobs_res = client.get("/api/v1/jobs")
    assert jobs_res.status_code == 200
    job_id = jobs_res.json()["items"][0]["id"]

    now = datetime.now(timezone.utc)
    deadline_at = (now + timedelta(hours=24)).isoformat()
    interview_at = (now + timedelta(hours=12)).isoformat()

    app_res = client.post(
        "/api/v1/applications",
        headers=_auth_header(token),
        json={
            "job_posting_id": job_id,
            "status": "Interview Scheduled",
            "deadline_at": deadline_at,
            "interview_at": interview_at,
        },
    )
    assert app_res.status_code == 201
    assert app_res.json()["deadline_at"] is not None
    assert app_res.json()["interview_at"] is not None

    eval_res = client.post(
        "/api/v1/notifications/evaluate",
        headers=_auth_header(token),
    )
    assert eval_res.status_code == 200
    eval_data = eval_res.json()
    assert eval_data["job_match_notifications"] >= 1
    assert eval_data["deadline_notifications"] == 1
    assert eval_data["interview_notifications"] == 1

    # Idempotency: second sweep should not create duplicate notifications
    eval_res_2 = client.post(
        "/api/v1/notifications/evaluate",
        headers=_auth_header(token),
    )
    assert eval_res_2.status_code == 200
    assert eval_res_2.json()["total_notifications_created"] == 0

    list_res = client.get("/api/v1/notifications", headers=_auth_header(token))
    assert list_res.status_code == 200
    data = list_res.json()
    event_types = {item["event_type"] for item in data["items"]}
    assert "job_match" in event_types
    assert "application_deadline" in event_types
    assert "interview_reminder" in event_types
    assert all(item["email_sent"] is True for item in data["items"])
    assert data["unread_count"] == data["total"]

    # Mark one read, then mark all read
    first_id = data["items"][0]["id"]
    read_one = client.post(
        f"/api/v1/notifications/{first_id}/read",
        headers=_auth_header(token),
    )
    assert read_one.status_code == 200
    assert read_one.json()["is_read"] is True

    read_all = client.post("/api/v1/notifications/read-all", headers=_auth_header(token))
    assert read_all.status_code == 200
    assert read_all.json()["marked_read"] == data["total"] - 1


def test_story_8_2_follow_up_draft_on_non_response_and_skip_on_reply(client, db_session):
    class FakeGmailService:
        def build_authorization_url(self, redirect_uri: str | None = None):
            return ("https://accounts.google.com/o/oauth2/v2/auth", redirect_uri or "", True)

        def exchange_code(self, code: str, redirect_uri: str | None = None):
            return GmailOAuthResult(
                sub="google-sub-82",
                email="candidate.82@gmail.com",
                access_token="fake-access-token",
                refresh_token="fake-refresh-token",
                scopes=["openid", "email", "https://www.googleapis.com/auth/gmail.send"],
            )

        def send_message(self, **kwargs) -> str:
            return "gmail-msg-82"

        def has_thread_reply(self, **kwargs) -> bool:
            return False

    client.app.dependency_overrides[get_gmail_oauth_service] = lambda: FakeGmailService()
    try:
        token = _register_candidate(client, "automation.82@example.com")

        # Connect Gmail OAuth
        connect_res = client.post(
            "/api/v1/outreach/gmail/connect",
            headers=_auth_header(token),
            json={"code": "fake-oauth-code"},
        )
        assert connect_res.status_code == 200

        jobs_res = client.get("/api/v1/jobs")
        job_id = jobs_res.json()["items"][0]["id"]

        rec_res = client.post(
            "/api/v1/outreach/recruiters/discover",
            headers=_auth_header(token),
            json={"job_posting_id": job_id},
        )
        assert rec_res.status_code == 200
        recruiter_id = rec_res.json()[0]["id"]

        # Create two outreach drafts and approve/send both
        draft1 = client.post(
            "/api/v1/outreach/emails/draft",
            headers=_auth_header(token),
            json={"recruiter_id": recruiter_id, "job_posting_id": job_id},
        ).json()
        draft2 = client.post(
            "/api/v1/outreach/emails/draft",
            headers=_auth_header(token),
            json={
                "recruiter_id": recruiter_id,
                "job_posting_id": job_id,
                "recipient_email": "replied.recruiter@example.com",
                "subject": "Replied Outreach",
            },
        ).json()

        for d_id in (draft1["id"], draft2["id"]):
            approve_res = client.post(
                f"/api/v1/outreach/emails/{d_id}/approve",
                headers=_auth_header(token),
                json={"approved": True},
            )
            assert approve_res.status_code == 200
            assert approve_res.json()["status"] == OutreachEmailStatus.APPROVED_SENT.value

        # Mark draft2 as having received a reply
        reply_res = client.post(
            f"/api/v1/outreach/emails/{draft2['id']}/mark-replied",
            headers=_auth_header(token),
        )
        assert reply_res.status_code == 200
        assert reply_res.json()["reply_detected_at"] is not None

        # Backdate sent_at by 8 calendar days (> 5 business days)
        eight_days_ago = datetime.now(timezone.utc) - timedelta(days=8)
        for row in db_session.query(OutreachEmailDraft).all():
            row.sent_at = eight_days_ago
        db_session.commit()

        counts = evaluate_non_response_follow_ups(
            db_session, gmail_service=FakeGmailService()
        )
        db_session.commit()

        assert counts["follow_up_drafts_created"] == 1
        assert counts["follow_up_notifications"] == 1

        # Verify follow-up draft exists in outreach list and is approval-gated ("draft")
        emails_res = client.get("/api/v1/outreach/emails", headers=_auth_header(token))
        assert emails_res.status_code == 200
        follow_ups = [e for e in emails_res.json() if e["is_follow_up"] is True]
        assert len(follow_ups) == 1
        assert follow_ups[0]["parent_draft_id"] == draft1["id"]
        assert follow_ups[0]["status"] == "draft"
        assert follow_ups[0]["subject"].startswith("Follow-up:")

        # Verify approval notification was enqueued
        notif_res = client.get(
            "/api/v1/notifications?event_type=follow_up_approval_required",
            headers=_auth_header(token),
        )
        assert notif_res.status_code == 200
        assert notif_res.json()["total"] == 1
    finally:
        client.app.dependency_overrides.pop(get_gmail_oauth_service, None)
