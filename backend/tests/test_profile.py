def _register_and_get_headers(client, email: str = "profile.user@example.com") -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "ProfilePass123!",
            "confirm_password": "ProfilePass123!",
            "full_name": "Alex Rivera",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_update_and_retrieve_structured_candidate_profile(client):
    headers = _register_and_get_headers(client)

    payload = {
        "full_name": "Alex Rivera",
        "phone": "+1-555-0199",
        "location": "San Francisco, CA",
        "linkedin_url": "https://linkedin.com/in/alexrivera",
        "portfolio_url": "https://alexrivera.dev",
        "experience_level": "Senior",
        "current_job_title": "Senior Backend Engineer",
        "summary": "Distributed systems and Python/FastAPI engineer.",
        "target_roles": ["Staff Backend Engineer", "AI Platform Engineer"],
        "employment_history": [
            {
                "company": "Acme Cloud",
                "title": "Senior Backend Engineer",
                "location": "Remote",
                "start_date": "2022-03",
                "is_current": True,
                "description": "Led API platform architecture.",
            }
        ],
        "education": [
            {
                "institution": "State University",
                "degree": "B.S.",
                "field_of_study": "Computer Science",
                "start_year": 2015,
                "end_year": 2019,
            }
        ],
        "technical_skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
        "soft_skills": ["Mentorship", "Technical Writing"],
        "certifications": [
            {
                "name": "AWS Certified Solutions Architect",
                "issuer": "Amazon",
                "issued_date": "2023-06",
            }
        ],
        "projects": [
            {
                "name": "CareerPilot Matcher",
                "description": "Explainable job scoring service.",
                "technologies": ["Python", "pgvector"],
            }
        ],
        "expected_salary_min": 160000,
        "expected_salary_max": 200000,
        "salary_currency": "USD",
        "notice_period_days": 30,
        "workplace_preference": "hybrid",
    }

    put_resp = client.put("/api/v1/profile", json=payload, headers=headers)
    assert put_resp.status_code == 200
    updated = put_resp.json()
    assert updated["location"] == "San Francisco, CA"
    assert updated["target_roles"] == ["Staff Backend Engineer", "AI Platform Engineer"]
    assert updated["technical_skills"] == ["Python", "FastAPI", "PostgreSQL", "Docker"]
    assert updated["workplace_preference"] == "hybrid"
    assert updated["expected_salary_max"] == 200000
    assert updated["notice_period_days"] == 30

    get_resp = client.get("/api/v1/profile", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["employment_history"][0]["company"] == "Acme Cloud"

    export_resp = client.get("/api/v1/profile/export", headers=headers)
    assert export_resp.status_code == 200
    assert export_resp.json()["profile"]["location"] == "San Francisco, CA"


def test_profile_validation_rejects_invalid_salary_and_workplace(client):
    headers = _register_and_get_headers(client, "invalid.profile@example.com")

    bad_salary = client.put(
        "/api/v1/profile",
        json={
            "expected_salary_min": 200000,
            "expected_salary_max": 100000,
            "workplace_preference": "remote",
        },
        headers=headers,
    )
    assert bad_salary.status_code == 422

    bad_workplace = client.put(
        "/api/v1/profile",
        json={"workplace_preference": "mars"},
        headers=headers,
    )
    assert bad_workplace.status_code == 422
