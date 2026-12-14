def _register_candidate(client, email: str, full_name: str = "CRM Tester") -> str:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
            "full_name": full_name,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["access_token"]


def test_application_assistant_and_crm_lifecycle(client):
    token = _register_candidate(client, "crm.candidate@example.com", "Alice Vance")
    headers = {"Authorization": f"Bearer {token}"}

    # Update verified candidate profile (leaving phone empty to test missing field handling)
    prof_resp = client.put(
        "/api/v1/profile",
        headers=headers,
        json={
            "full_name": "Alice Vance",
            "location": "Austin, TX",
            "current_job_title": "Senior Python Engineer",
            "technical_skills": ["Python", "FastAPI", "PostgreSQL"],
            "expected_salary_min": 140000,
            "expected_salary_max": 175000,
            "notice_period_days": 14,
            "workplace_preference": "remote",
        },
    )
    assert prof_resp.status_code == 200, prof_resp.text

    jobs_resp = client.get("/api/v1/jobs")
    assert jobs_resp.status_code == 200
    job = jobs_resp.json()["items"][0]
    job_id = job["id"]

    # 1. Track application in CRM
    create_resp = client.post(
        "/api/v1/applications",
        headers=headers,
        json={"job_posting_id": job_id, "status": "Saved"},
    )
    assert create_resp.status_code == 201, create_resp.text
    app_data = create_resp.json()
    app_id = app_data["id"]
    assert app_data["status"] == "Saved"
    assert app_data["review_status"] == "not_prepared"
    assert app_data["job"]["source_provider"] == job["source_provider"]
    assert app_data["job"]["original_application_url"] == job["original_application_url"]

    # 2. List CRM applications and verify all 13 standard statuses are returned
    list_resp = client.get("/api/v1/applications", headers=headers)
    assert list_resp.status_code == 200
    list_data = list_resp.json()
    assert list_data["total"] == 1
    assert list_data["statuses"] == [
        "Saved",
        "Matched",
        "Resume Generated",
        "Ready to Apply",
        "Applied",
        "Recruiter Contacted",
        "Follow-up Required",
        "Response Received",
        "Interview Scheduled",
        "Interview Completed",
        "Rejected",
        "Offer Received",
        "Withdrawn",
    ]

    # 3. Prepare tailored cover letter and pre-populated form answers
    prep_resp = client.post(f"/api/v1/applications/{app_id}/prepare", headers=headers)
    assert prep_resp.status_code == 200, prep_resp.text
    prep_data = prep_resp.json()
    assert prep_data["review_status"] == "pending_review"
    assert "Alice Vance" in prep_data["cover_letter_text"]
    assert job["company"] in prep_data["cover_letter_text"]

    answers_by_key = {a["key"]: a for a in prep_data["form_answers"]}
    assert answers_by_key["full_name"]["answer"] == "Alice Vance"
    assert answers_by_key["full_name"]["source"] == "verified_profile"
    assert answers_by_key["email"]["answer"] == "crm.candidate@example.com"
    assert answers_by_key["location"]["answer"] == "Austin, TX"
    assert answers_by_key["phone"]["answer"] == ""
    assert answers_by_key["phone"]["source"] == "missing_in_profile"
    assert answers_by_key["phone"]["needs_review"] is True

    # 4. Candidate edits and explicitly approves materials prior to external submission
    updated_answers = prep_data["form_answers"]
    for item in updated_answers:
        if item["key"] == "phone":
            item["answer"] = "+1-512-555-0199"
            item["needs_review"] = False

    approve_resp = client.put(
        f"/api/v1/applications/{app_id}/assistant",
        headers=headers,
        json={
            "cover_letter_text": prep_data["cover_letter_text"] + "\n\nReviewed by candidate.",
            "form_answers": updated_answers,
            "approve_review": True,
        },
    )
    assert approve_resp.status_code == 200, approve_resp.text
    approved = approve_resp.json()
    assert approved["review_status"] == "approved"
    assert approved["reviewed_at"] is not None
    assert approved["status"] == "Ready to Apply"

    # 5. Transition statuses across CRM lifecycle
    for next_status in ("Applied", "Interview Scheduled", "Offer Received"):
        tr_resp = client.patch(
            f"/api/v1/applications/{app_id}/status",
            headers=headers,
            json={"status": next_status, "note": f"Updated to {next_status}"},
        )
        assert tr_resp.status_code == 200, tr_resp.text
        assert tr_resp.json()["status"] == next_status

    # Invalid status rejected
    bad_status_resp = client.patch(
        f"/api/v1/applications/{app_id}/status",
        headers=headers,
        json={"status": "NonExistentStatus"},
    )
    assert bad_status_resp.status_code == 422

    # 6. Add note and inspect complete activity history
    note_resp = client.post(
        f"/api/v1/applications/{app_id}/activities",
        headers=headers,
        json={"summary": "Spoke with hiring manager about system design round"},
    )
    assert note_resp.status_code == 201

    detail_resp = client.get(f"/api/v1/applications/{app_id}", headers=headers)
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["applied_at"] is not None
    activity_types = [a["activity_type"] for a in detail["activities"]]
    assert "created" in activity_types
    assert "assistant_prepared" in activity_types
    assert "review_approved" in activity_types
    assert "status_changed" in activity_types
    assert "note_added" in activity_types

    # 7. Isolation: another user cannot access this application
    other_token = _register_candidate(client, "other.crm@example.com", "Other User")
    other_resp = client.get(
        f"/api/v1/applications/{app_id}",
        headers={"Authorization": f"Bearer {other_token}"},
    )
    assert other_resp.status_code == 404
