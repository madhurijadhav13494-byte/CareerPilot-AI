import uuid
from datetime import datetime, timezone

from app.models.job import JobPosting
from app.models.profile import CandidateProfile
from app.services.job_matching import FACTOR_WEIGHTS, evaluate_job_compatibility


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_weighted_compatibility_engine_factors_and_skill_categories():
    profile = CandidateProfile(
        user_id=uuid.uuid4(),
        location="New York, NY",
        experience_level="senior",
        current_job_title="Senior Backend Engineer",
        target_roles=["Senior Backend Engineer"],
        technical_skills=["Python", "FastAPI", "Docker", "SQL"],
        education=[
            {
                "institution": "State University",
                "degree": "Bachelor of Science",
                "field_of_study": "Computer Science",
            }
        ],
        employment_history=[
            {"company": "Acme", "title": "Backend Engineer", "start_date": "2020-01"}
        ],
        workplace_preference="hybrid",
    )
    job = JobPosting(
        id=uuid.uuid4(),
        external_id="match-1",
        source_provider="authorized_feed",
        dedup_key="test::senior backend engineer",
        job_title="Senior Backend Engineer",
        company="TestCorp",
        location="New York, NY",
        workplace_type="hybrid",
        experience_level="senior",
        description=(
            "Build APIs with Python, FastAPI, PostgreSQL, Kubernetes, and Terraform. "
            "Bachelor's degree required."
        ),
        requirements=["Python", "FastAPI", "PostgreSQL", "Kubernetes", "Terraform"],
        posting_date=datetime.now(timezone.utc),
        original_application_url="https://example.com/jobs/match-1",
        is_active=True,
    )

    result = evaluate_job_compatibility(profile, job)

    assert len(result.factors) == 4
    factor_map = {f.factor: f for f in result.factors}
    assert set(factor_map.keys()) == set(FACTOR_WEIGHTS.keys())
    assert abs(sum(f.weight for f in result.factors) - 1.0) < 1e-6

    expected_overall = round(sum(f.weighted_score for f in result.factors))
    assert result.overall_score == expected_overall
    assert 0 <= result.overall_score <= 100

    assert "Python" in result.matched_skills
    assert "FastAPI" in result.matched_skills
    # SQL partially matches PostgreSQL; Docker partially matches Kubernetes
    assert "PostgreSQL" in result.partially_matched_skills
    assert "Kubernetes" in result.partially_matched_skills
    # Terraform is not in profile
    assert "Terraform" in result.unmentioned_competencies
    assert factor_map["education_requirements"].status == "matched"
    assert factor_map["location_preferences"].status == "matched"
    assert result.unpopulated_profile_fields == []


def test_unpopulated_optional_profile_fields_not_penalized_as_missing():
    empty_profile = CandidateProfile(
        user_id=uuid.uuid4(),
        location=None,
        experience_level=None,
        current_job_title=None,
        target_roles=[],
        technical_skills=[],
        soft_skills=[],
        education=[],
        employment_history=[],
        certifications=[],
        projects=[],
        workplace_preference="remote",
    )
    job = JobPosting(
        id=uuid.uuid4(),
        external_id="match-empty-1",
        source_provider="greenhouse",
        dedup_key="test::platform engineer",
        job_title="Platform Engineer",
        company="CloudScale",
        location="San Francisco, CA",
        workplace_type="hybrid",
        experience_level="senior",
        description="Requires Python, Kubernetes, and a Bachelor's degree in Computer Science.",
        requirements=["Python", "Kubernetes"],
        posting_date=datetime.now(timezone.utc),
        original_application_url="https://example.com/jobs/match-empty-1",
        is_active=True,
    )

    result = evaluate_job_compatibility(empty_profile, job)

    assert set(result.unpopulated_profile_fields) >= {
        "technical_skills",
        "experience_level",
        "education",
        "location",
    }
    assert result.matched_skills == []
    assert result.partially_matched_skills == []
    assert "Python" in result.unmentioned_competencies
    assert "Kubernetes" in result.unmentioned_competencies

    factor_map = {f.factor: f for f in result.factors}
    assert factor_map["technical_skills"].status == "not_provided"
    assert factor_map["technical_skills"].score == 50
    assert factor_map["professional_experience"].status == "not_provided"
    assert factor_map["education_requirements"].status == "not_provided"


def test_job_compatibility_and_ranked_matches_api(client, db_session):
    # Unauthenticated requests are rejected
    assert client.get("/api/v1/jobs/matches").status_code == 401

    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "matcher@example.com",
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
            "full_name": "Match Candidate",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]

    # Update profile with backend skills
    put_resp = client.put(
        "/api/v1/profile",
        headers=_auth_header(token),
        json={
            "location": "New York, NY",
            "experience_level": "senior",
            "current_job_title": "Senior Backend Engineer",
            "target_roles": ["Senior Backend Engineer"],
            "technical_skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
            "workplace_preference": "hybrid",
        },
    )
    assert put_resp.status_code == 200

    matches_resp = client.get("/api/v1/jobs/matches", headers=_auth_header(token))
    assert matches_resp.status_code == 200
    matches_data = matches_resp.json()
    assert matches_data["total"] == 6
    scores = [item["compatibility"]["overall_score"] for item in matches_data["items"]]
    assert scores == sorted(scores, reverse=True)

    top_job_id = matches_data["items"][0]["job"]["id"]
    compat_resp = client.get(
        f"/api/v1/jobs/{top_job_id}/compatibility",
        headers=_auth_header(token),
    )
    assert compat_resp.status_code == 200
    compat = compat_resp.json()
    assert compat["job_id"] == top_job_id
    assert len(compat["factors"]) == 4
    assert "matched_skills" in compat
    assert "partially_matched_skills" in compat
    assert "unmentioned_competencies" in compat

    # Expired/inactive job returns 404 for compatibility
    inactive_job = db_session.query(JobPosting).filter(JobPosting.is_active.is_(False)).first()
    assert inactive_job is not None
    inactive_resp = client.get(
        f"/api/v1/jobs/{inactive_job.id}/compatibility",
        headers=_auth_header(token),
    )
    assert inactive_resp.status_code == 404
