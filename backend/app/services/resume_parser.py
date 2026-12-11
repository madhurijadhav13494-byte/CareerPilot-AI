import io
import json
import logging
import re
from typing import Any

import docx
import httpx
from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.profile import CandidateProfile
from app.models.user import User

logger = logging.getLogger(__name__)

KNOWN_TECH_SKILLS = [
    "Python",
    "TypeScript",
    "JavaScript",
    "React",
    "Next.js",
    "FastAPI",
    "Django",
    "Flask",
    "Node.js",
    "PostgreSQL",
    "MySQL",
    "MongoDB",
    "Redis",
    "Docker",
    "Kubernetes",
    "AWS",
    "GCP",
    "Azure",
    "Terraform",
    "GraphQL",
    "REST",
    "SQL",
    "Git",
    "CI/CD",
    "Java",
    "Go",
    "Rust",
    "C++",
    "Tailwind CSS",
    "PyTorch",
    "TensorFlow",
    "Celery",
]

KNOWN_SOFT_SKILLS = [
    "Communication",
    "Leadership",
    "Teamwork",
    "Problem Solving",
    "Mentoring",
    "Collaboration",
    "Agile",
    "Project Management",
    "Stakeholder Management",
]

SECTION_HEADERS = {
    "summary": ["summary", "professional summary", "profile", "objective", "about"],
    "experience": [
        "experience",
        "work experience",
        "professional experience",
        "employment history",
        "work history",
    ],
    "education": ["education", "academic background", "academics"],
    "projects": ["projects", "key projects", "personal projects"],
    "skills": ["skills", "technical skills", "core competencies", "technologies"],
    "certifications": ["certifications", "licenses", "certificates"],
}


def extract_text_from_bytes(data: bytes, filename: str) -> str:
    """Deterministically extract plain text from PDF or DOCX bytes."""
    lower = filename.lower()
    if lower.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(data))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages).strip()
    if lower.endswith(".docx"):
        doc = docx.Document(io.BytesIO(data))
        parts = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    parts.append(row_text)
        return "\n".join(parts).strip()
    raise ValueError(f"Unsupported file extension for text extraction: {filename}")


def _split_into_sections(text: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {"header": []}
    current = "header"
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        normalized = re.sub(r"[:\-–—_]+$", "", line).strip().lower()
        matched_section = None
        if len(normalized) <= 45:
            for section_key, aliases in SECTION_HEADERS.items():
                if normalized in aliases:
                    matched_section = section_key
                    break
        if matched_section:
            current = matched_section
            sections.setdefault(current, [])
        else:
            sections.setdefault(current, []).append(line)
    return sections


def _extract_contact(text: str, header_lines: list[str]) -> dict[str, Any]:
    email_match = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)
    phone_match = re.search(r"(?:\+?\d[\d\s\-().]{7,}\d)", text)
    linkedin_match = re.search(r"https?://(?:www\.)?linkedin\.com/in/[A-Za-z0-9_-]+/?", text, re.I)
    portfolio_match = re.search(
        r"https?://(?:www\.)?(?:github\.com/[A-Za-z0-9_-]+|[A-Za-z0-9.-]+\.[a-z]{2,}/?)",
        text,
        re.I,
    )
    portfolio_url = None
    if portfolio_match and (
        not linkedin_match or portfolio_match.group(0) != linkedin_match.group(0)
    ):
        portfolio_url = portfolio_match.group(0)

    full_name = None
    for line in header_lines[:4]:
        if "@" in line or "http" in line.lower() or re.search(r"\d{4,}", line):
            continue
        if 2 <= len(line.split()) <= 5:
            full_name = line
            break

    location = None
    for line in header_lines[:6]:
        loc_match = re.search(
            r"\b([A-Z][a-zA-Z\s]+,\s*[A-Z]{2}|[A-Z][a-zA-Z\s]+,\s*[A-Z][a-zA-Z\s]+)\b",
            line,
        )
        if loc_match and "@" not in line:
            location = loc_match.group(1).strip()
            break

    return {
        "full_name": full_name,
        "email": email_match.group(0) if email_match else None,
        "phone": phone_match.group(0).strip() if phone_match else None,
        "location": location,
        "linkedin_url": linkedin_match.group(0) if linkedin_match else None,
        "portfolio_url": portfolio_url,
    }


def _parse_experience(lines: list[str]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    date_pattern = re.compile(
        r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)?\s*\d{4})\s*[-–—to]+\s*(Present|Current|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)?\s*\d{4})",
        re.I,
    )
    current_item: dict[str, Any] | None = None

    for line in lines:
        date_match = date_pattern.search(line)
        if date_match or ("|" in line and not line.startswith(("•", "-", "*"))):
            if current_item:
                items.append(current_item)
            clean_title = date_pattern.sub("", line).strip(" |-–—")
            parts = [
                p.strip()
                for p in re.split(r"\s+at\s+|\s*\|\s*|\s*-\s*", clean_title, maxsplit=1)
                if p.strip()
            ]
            title = parts[0] if parts else "Software Engineer"
            company = parts[1] if len(parts) > 1 else "Company"
            start_date = date_match.group(1).strip() if date_match else "2022"
            end_raw = date_match.group(2).strip() if date_match else "Present"
            is_current = end_raw.lower() in ("present", "current")
            current_item = {
                "company": company,
                "title": title,
                "location": None,
                "start_date": start_date,
                "end_date": None if is_current else end_raw,
                "is_current": is_current,
                "description": "",
            }
        elif current_item:
            bullet = line.lstrip("•-* ").strip()
            current_item["description"] = (
                f"{current_item['description']}\n{bullet}".strip()
                if current_item["description"]
                else bullet
            )
        else:
            current_item = {
                "company": "Experience",
                "title": line[:120],
                "location": None,
                "start_date": "2022",
                "end_date": None,
                "is_current": True,
                "description": "",
            }

    if current_item:
        items.append(current_item)
    return items


def _parse_education(lines: list[str]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for line in lines:
        years = [int(y) for y in re.findall(r"\b(19\d{2}|20\d{2})\b", line)]
        clean = re.sub(r"\b(19\d{2}|20\d{2})\b", "", line).strip(" ,|-–—")
        parts = [
            p.strip()
            for p in re.split(r"\s*\|\s*|\s*,\s*|\s*-\s*", clean, maxsplit=1)
            if p.strip()
        ]
        degree = parts[0] if parts else line
        institution = parts[1] if len(parts) > 1 else "University"
        items.append(
            {
                "institution": institution,
                "degree": degree,
                "field_of_study": None,
                "start_year": years[0] if len(years) >= 2 else None,
                "end_year": years[-1] if years else None,
                "grade": None,
            }
        )
    return items


def _parse_projects(lines: list[str]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for line in lines:
        clean = line.lstrip("•-* ").strip()
        if not clean:
            continue
        if ":" in clean:
            name, desc = clean.split(":", 1)
        elif " - " in clean:
            name, desc = clean.split(" - ", 1)
        else:
            name, desc = clean[:80], clean
        techs = [s for s in KNOWN_TECH_SKILLS if re.search(rf"\b{re.escape(s)}\b", clean, re.I)]
        items.append(
            {
                "name": name.strip(),
                "description": desc.strip(),
                "url": None,
                "technologies": techs,
            }
        )
    return items


def _parse_certifications(lines: list[str]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for line in lines:
        clean = line.lstrip("•-* ").strip()
        if clean:
            items.append(
                {"name": clean, "issuer": None, "issued_date": None, "credential_url": None}
            )
    return items


def parse_resume_deterministic(text: str) -> dict[str, Any]:
    """Deterministically parse resume text into structured candidate sections."""
    sections = _split_into_sections(text)
    contact = _extract_contact(text, sections.get("header", []))
    summary = " ".join(sections.get("summary", [])).strip() or None
    employment_history = _parse_experience(sections.get("experience", []))
    education = _parse_education(sections.get("education", []))
    projects = _parse_projects(sections.get("projects", []))
    certifications = _parse_certifications(sections.get("certifications", []))

    skill_text = "\n".join(sections.get("skills", [])) + "\n" + text
    technical_skills = [
        skill
        for skill in KNOWN_TECH_SKILLS
        if re.search(rf"\b{re.escape(skill)}\b", skill_text, re.I)
    ]
    for raw_skill_line in sections.get("skills", []):
        for token in re.split(r"[,|•/]+", raw_skill_line):
            cleaned = token.strip()
            if 2 <= len(cleaned) <= 32 and cleaned not in technical_skills:
                if cleaned.lower() not in {s.lower() for s in KNOWN_SOFT_SKILLS}:
                    technical_skills.append(cleaned)

    soft_skills = [
        skill
        for skill in KNOWN_SOFT_SKILLS
        if re.search(rf"\b{re.escape(skill)}\b", skill_text, re.I)
    ]

    return {
        "contact": contact,
        "summary": summary,
        "employment_history": employment_history,
        "education": education,
        "projects": projects,
        "technical_skills": technical_skills[:30],
        "soft_skills": soft_skills[:15],
        "certifications": certifications,
        "detected_sections": [k for k in sections.keys() if k != "header" and sections[k]],
    }


def needs_llm_fallback(parsed: dict[str, Any], text: str) -> bool:
    """Return True if deterministic parsing yielded sparse structure on non-trivial text."""
    if len(text.strip()) < 80:
        return False
    populated = sum(
        [
            bool(parsed.get("employment_history")),
            bool(parsed.get("education")),
            bool(parsed.get("technical_skills")),
            bool(parsed.get("summary")),
        ]
    )
    return populated < 2


def parse_resume_with_llm_fallback(text: str) -> tuple[dict[str, Any], str]:
    """Run deterministic parser first, falling back to structured LLM extraction if needed."""
    parsed = parse_resume_deterministic(text)
    if not needs_llm_fallback(parsed, text):
        return parsed, "deterministic"

    settings = get_settings()
    if not settings.OPENAI_API_KEY:
        return parsed, "deterministic"

    try:
        resp = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": "gpt-4o-mini",
                "response_format": {"type": "json_object"},
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "Extract resume sections as JSON with keys: "
                            "contact (full_name, email, phone, location, "
                            "linkedin_url, portfolio_url), "
                            "summary, employment_history, education, projects, technical_skills, "
                            "soft_skills, certifications."
                        ),
                    },
                    {"role": "user", "content": text[:8000]},
                ],
                "temperature": 0,
            },
            timeout=20.0,
        )
        resp.raise_for_status()
        llm_json = json.loads(resp.json()["choices"][0]["message"]["content"])
        for key in (
            "contact",
            "summary",
            "employment_history",
            "education",
            "projects",
            "technical_skills",
            "soft_skills",
            "certifications",
        ):
            if llm_json.get(key):
                parsed[key] = llm_json[key]
        return parsed, "llm_fallback"
    except Exception as exc:
        logger.warning("LLM fallback failed, keeping deterministic parse: %s", exc)
        return parsed, "deterministic"


def populate_candidate_profile(db: Session, user: User, parsed: dict[str, Any]) -> CandidateProfile:
    """Populate candidate profile fields from parsed resume sections."""
    profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    if not profile:
        profile = CandidateProfile(user_id=user.id, full_name=user.full_name)
        db.add(profile)
        db.flush()

    contact = parsed.get("contact") or {}
    if contact.get("full_name") and not profile.full_name:
        profile.full_name = contact["full_name"]
    if contact.get("phone") and not profile.phone:
        profile.phone = contact["phone"]
    if contact.get("location") and not profile.location:
        profile.location = contact["location"]
    if contact.get("linkedin_url") and not profile.linkedin_url:
        profile.linkedin_url = contact["linkedin_url"]
    if contact.get("portfolio_url") and not profile.portfolio_url:
        profile.portfolio_url = contact["portfolio_url"]

    if parsed.get("summary"):
        profile.summary = parsed["summary"]
    if parsed.get("employment_history"):
        profile.employment_history = parsed["employment_history"]
        if not profile.current_job_title:
            profile.current_job_title = parsed["employment_history"][0].get("title")
    if parsed.get("education"):
        profile.education = parsed["education"]
    if parsed.get("projects"):
        profile.projects = parsed["projects"]
    if parsed.get("technical_skills"):
        profile.technical_skills = parsed["technical_skills"]
    if parsed.get("soft_skills"):
        profile.soft_skills = parsed["soft_skills"]
    if parsed.get("certifications"):
        profile.certifications = parsed["certifications"]

    return profile
