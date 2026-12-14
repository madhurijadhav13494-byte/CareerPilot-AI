def _register_candidate(client, email: str, full_name: str = "Interview Tester") -> str:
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


def test_mock_interview_domains_and_job_targeted_lifecycle(client):
    token = _register_candidate(client, "interview.candidate@example.com", "Alex Rivera")
    headers = {"Authorization": f"Bearer {token}"}

    # Update profile so context-aware questions can reference candidate skills
    prof_resp = client.put(
        "/api/v1/profile",
        headers=headers,
        json={
            "full_name": "Alex Rivera",
            "current_job_title": "Backend Engineer",
            "technical_skills": ["Python", "FastAPI", "PostgreSQL"],
            "workplace_preference": "remote",
        },
    )
    assert prof_resp.status_code == 200, prof_resp.text

    domains_resp = client.get("/api/v1/interviews/domains", headers=headers)
    assert domains_resp.status_code == 200
    domains_data = domains_resp.json()
    assert domains_data["domains"] == [
        "Python",
        "Java",
        "DSA",
        "ML",
        "System Design",
        "Data Engineering",
        "Behavioral",
    ]
    assert domains_data["input_modes"] == ["text", "voice"]

    jobs_resp = client.get("/api/v1/jobs")
    assert jobs_resp.status_code == 200
    job = jobs_resp.json()["items"][0]

    # 1. Start Python mock interview targeting a specific job
    start_resp = client.post(
        "/api/v1/interviews/sessions",
        headers=headers,
        json={
            "domain": "Python",
            "job_posting_id": job["id"],
            "input_mode": "text",
            "question_count": 3,
        },
    )
    assert start_resp.status_code == 201, start_resp.text
    session = start_resp.json()
    session_id = session["id"]
    assert session["status"] == "in_progress"
    assert session["domain"] == "Python"
    assert session["job_title"] == job["job_title"]
    assert session["company"] == job["company"]
    assert len(session["questions"]) == 3
    assert job["company"] in session["questions"][0]["prompt"]

    # 2. Submit responses (mix of strong text and voice transcript)
    q1, q2, q3 = session["questions"]
    submit_resp = client.post(
        f"/api/v1/interviews/sessions/{session_id}/submit",
        headers=headers,
        json={
            "responses": [
                {
                    "question_id": q1["id"],
                    "answer_text": (
                        "Python's GIL serializes bytecode execution in a single process, so for "
                        "io-bound workloads asyncio or threading works well, whereas for cpu-bound "
                        "tasks multiprocessing avoids contention because each worker has its own "
                        "memory space. For example, we avoid blocking the event loop in production."
                    ),
                    "input_mode": "text",
                },
                {
                    "question_id": q2["id"],
                    "answer_text": (
                        "We use Pydantic for strict schema validation, FastAPI dependency "
                        "injection for per-request database session management, connection pool "
                        "tuning, and atomic transactions so concurrent traffic stays reliable."
                    ),
                    "input_mode": "voice",
                    "transcript_confidence": 0.94,
                    "duration_seconds": 42,
                },
                {
                    "question_id": q3["id"],
                    "answer_text": "Generators yield items lazily.",
                    "input_mode": "text",
                },
            ]
        },
    )
    assert submit_resp.status_code == 200, submit_resp.text
    evaluated = submit_resp.json()
    assert evaluated["status"] == "completed"
    assert evaluated["overall_score"] is not None
    assert 0 <= evaluated["overall_score"] <= 100
    assert "Python" in evaluated["feedback_summary"]
    assert len(evaluated["improvement_suggestions"]) >= 1
    assert len(evaluated["question_evaluations"]) == 3

    # Stronger answers (q1, q2) should score higher than brief answer (q3)
    eval_by_q = {e["question_id"]: e for e in evaluated["question_evaluations"]}
    assert eval_by_q[q1["id"]]["score"] > eval_by_q[q3["id"]]["score"]
    assert eval_by_q[q2["id"]]["score"] > eval_by_q[q3["id"]]["score"]
    assert len(eval_by_q[q3["id"]]["gaps"]) >= 1

    # 3. Verify historical performance log
    history_resp = client.get("/api/v1/interviews/sessions", headers=headers)
    assert history_resp.status_code == 200
    history = history_resp.json()
    assert history["total"] == 1
    assert history["completed_count"] == 1
    assert history["average_score"] == float(evaluated["overall_score"])
    assert history["items"][0]["id"] == session_id

    # 4. Re-submitting completed session returns 400
    resubmit = client.post(
        f"/api/v1/interviews/sessions/{session_id}/submit",
        headers=headers,
        json={"responses": [{"question_id": q1["id"], "answer_text": "Retry"}]},
    )
    assert resubmit.status_code == 400


def test_mock_interview_all_domains_and_isolation(client):
    token_a = _register_candidate(client, "interview.a@example.com", "User A")
    token_b = _register_candidate(client, "interview.b@example.com", "User B")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Verify all 7 domains can initiate sessions
    for domain in ["Java", "DSA", "ML", "System Design", "Data Engineering", "Behavioral"]:
        resp = client.post(
            "/api/v1/interviews/sessions",
            headers=headers_a,
            json={"domain": domain, "input_mode": "voice", "question_count": 2},
        )
        assert resp.status_code == 201, f"Failed for {domain}: {resp.text}"
        data = resp.json()
        assert data["domain"] == domain
        assert data["input_mode"] == "voice"
        assert len(data["questions"]) == 2

    # User B cannot access User A's session
    sessions_a = client.get("/api/v1/interviews/sessions", headers=headers_a).json()["items"]
    session_a_id = sessions_a[0]["id"]
    forbidden_get = client.get(f"/api/v1/interviews/sessions/{session_a_id}", headers=headers_b)
    assert forbidden_get.status_code == 404

    # Domain filter works
    dsa_only = client.get("/api/v1/interviews/sessions?domain=DSA", headers=headers_a).json()
    assert dsa_only["total"] == 1
    assert dsa_only["items"][0]["domain"] == "DSA"
