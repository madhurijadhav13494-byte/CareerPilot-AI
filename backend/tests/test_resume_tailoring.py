import io

import docx
from pypdf import PdfReader

from app.services.resume_tailor import validate_factual_consistency


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register_and_populate_profile(client, email: str) -> str:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
            "full_name": "Tailor Candidate",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]

    profile_res = client.put(
        "/api/v1/profile",
        headers=_auth_header(token),
        json={
            "full_name": "Tailor Candidate",
            "location": "New York, NY",
            "current_job_title": "Backend Engineer",
            "summary": "Backend engineer building resilient APIs and distributed systems.",
            "target_roles": ["Senior Backend Engineer"],
            "technical_skills": ["GraphQL", "Python", "FastAPI", "PostgreSQL", "Docker"],
            "soft_skills": ["Communication", "Leadership"],
            "employment_history": [
                {
                    "company": "Acme Cloud",
                    "title": "Backend Engineer",
                    "start_date": "2021-03",
                    "end_date": "2024-06",
                    "is_current": False,
                    "description": "Designed Python and FastAPI microservices on PostgreSQL.",
                }
            ],
            "education": [
                {
                    "institution": "State University",
                    "degree": "Bachelor of Science",
                    "field_of_study": "Computer Science",
                    "start_year": 2016,
                    "end_year": 2020,
                }
            ],
            "certifications": [
                {
                    "name": "AWS Certified Developer",
                    "issuer": "Amazon Web Services",
                    "issued_date": "2023-05",
                }
            ],
            "projects": [
                {
                    "name": "API Gateway",
                    "description": "High-throughput gateway in Python.",
                    "technologies": ["Python", "Redis"],
                }
            ],
            "workplace_preference": "hybrid",
        },
    )
    assert profile_res.status_code == 200
    return token


def test_tailor_resume_multi_template_pdf_docx_and_diff(client):
    token = _register_and_populate_profile(client, "tailor.e2e@example.com")

    templates_res = client.get("/api/v1/resumes/templates")
    assert templates_res.status_code == 200
    template_ids = [t["id"] for t in templates_res.json()]
    assert {"classic_ats", "modern_minimal", "executive_compact"}.issubset(set(template_ids))

    jobs_res = client.get("/api/v1/jobs")
    assert jobs_res.status_code == 200
    jobs = jobs_res.json()["items"]
    assert len(jobs) > 0
    target_job = jobs[0]

    # Use modern_minimal so section order is reordered (skills before experience)
    tailor_res = client.post(
        "/api/v1/resumes/tailor",
        headers=_auth_header(token),
        json={"job_posting_id": target_job["id"], "template_id": "modern_minimal"},
    )
    assert tailor_res.status_code == 201
    tailored = tailor_res.json()
    assert tailored["status"] == "completed"
    assert tailored["template_id"] == "modern_minimal"
    assert tailored["validation_report"]["passed"] is True
    assert tailored["validation_report"]["rejected_claims"] == []
    assert tailored["pdf_storage_key"] is not None
    assert tailored["docx_storage_key"] is not None

    # Verify PDF download & ATS text extractability
    pdf_res = client.get(
        f"/api/v1/resumes/tailored/{tailored['id']}/download?format=pdf",
        headers=_auth_header(token),
    )
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    reader = PdfReader(io.BytesIO(pdf_res.content))
    pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "Tailor Candidate" in pdf_text
    assert "Acme Cloud" in pdf_text
    assert "AWS Certified Developer" in pdf_text

    # Verify DOCX download & content
    docx_res = client.get(
        f"/api/v1/resumes/tailored/{tailored['id']}/download?format=docx",
        headers=_auth_header(token),
    )
    assert docx_res.status_code == 200
    doc = docx.Document(io.BytesIO(docx_res.content))
    docx_text = "\n".join(p.text for p in doc.paragraphs)
    assert "Tailor Candidate" in docx_text
    assert "Acme Cloud" in docx_text

    # Verify Story 5.3 comparison & diff endpoint
    cmp_res = client.get(
        f"/api/v1/resumes/tailored/{tailored['id']}/compare",
        headers=_auth_header(token),
    )
    assert cmp_res.status_code == 200
    diff = cmp_res.json()["diff_summary"]
    assert diff["summary_diff"]["changed"] is True
    assert any(tok["type"] == "insert" for tok in diff["summary_diff"]["tokens"])
    assert diff["section_order_changes"]["reordered"] is True
    assert diff["section_order_changes"]["tailored_order"][1] == "skills"


def test_factual_consistency_rejects_hallucinated_experience_dates_and_skills(client):
    token = _register_and_populate_profile(client, "hallucination.check@example.com")
    jobs_res = client.get("/api/v1/jobs")
    target_job = jobs_res.json()["items"][0]

    # Attempt to inject unverified employment history, wrong date, and unverified skill
    bad_res = client.post(
        "/api/v1/resumes/tailor",
        headers=_auth_header(token),
        json={
            "job_posting_id": target_job["id"],
            "template_id": "classic_ats",
            "proposed_overrides": {
                "technical_skills": ["Python", "Quantum Computing"],
                "employment_history": [
                    {
                        "company": "Fabricated Corp",
                        "title": "Principal Architect",
                        "start_date": "2019-01",
                        "end_date": "2021-01",
                        "is_current": False,
                    }
                ],
            },
        },
    )
    assert bad_res.status_code == 422
    detail = bad_res.json()["detail"]
    report = detail["validation_report"]
    assert report["passed"] is False
    categories = {c["category"] for c in report["rejected_claims"]}
    assert "skill" in categories
    assert "employment_history" in categories


def test_validate_factual_consistency_unit_catches_date_mismatch():
    baseline = {
        "summary": "Engineer since 2021.",
        "technical_skills": ["Python"],
        "soft_skills": [],
        "employment_history": [
            {
                "company": "Acme",
                "title": "Engineer",
                "start_date": "2021-01",
                "end_date": "2023-01",
                "is_current": False,
            }
        ],
        "education": [],
        "certifications": [{"name": "CKA", "issued_date": "2022-04"}],
        "projects": [],
    }
    hallucinated = {
        "summary": "Engineer since 2018.",
        "technical_skills": ["Python"],
        "soft_skills": [],
        "employment_history": [
            {
                "company": "Acme",
                "title": "Engineer",
                "start_date": "2018-01",
                "end_date": "2023-01",
                "is_current": False,
            }
        ],
        "education": [],
        "certifications": [{"name": "CKA", "issued_date": "2022-04"}],
        "projects": [],
    }
    report = validate_factual_consistency(baseline, hallucinated)
    assert report["passed"] is False
    categories = {c["category"] for c in report["rejected_claims"]}
    assert "employment_date" in categories
    assert "unverified_year" in categories
