import re
from difflib import SequenceMatcher
from typing import Any

from app.models.job import JobPosting
from app.models.profile import CandidateProfile
from app.models.user import User

DEFAULT_SECTION_ORDER = [
    "summary",
    "experience",
    "skills",
    "projects",
    "education",
    "certifications",
]

RESUME_TEMPLATES: dict[str, dict[str, Any]] = {
    "classic_ats": {
        "id": "classic_ats",
        "name": "Classic ATS",
        "description": (
            "Traditional chronological layout with standard headings for maximum ATS compatibility."
        ),
        "section_order": [
            "summary",
            "experience",
            "skills",
            "projects",
            "education",
            "certifications",
        ],
        "accent": "slate",
    },
    "modern_minimal": {
        "id": "modern_minimal",
        "name": "Modern Minimal",
        "description": (
            "Skills-forward layout that highlights matched technical competencies above experience."
        ),
        "section_order": [
            "summary",
            "skills",
            "experience",
            "projects",
            "education",
            "certifications",
        ],
        "accent": "indigo",
    },
    "executive_compact": {
        "id": "executive_compact",
        "name": "Executive Compact",
        "description": (
            "Impact-oriented layout prioritizing leadership, key projects, and credentials."
        ),
        "section_order": [
            "summary",
            "experience",
            "projects",
            "skills",
            "certifications",
            "education",
        ],
        "accent": "emerald",
    },
}


def get_template_list() -> list[dict[str, Any]]:
    return list(RESUME_TEMPLATES.values())


def _normalize_text(value: str | None) -> str:
    return (value or "").strip().lower()


def _extract_job_keywords(job: JobPosting) -> list[str]:
    raw_tokens: list[str] = []
    for req in job.requirements or []:
        raw_tokens.append(req.strip())
    title_words = re.findall(r"[A-Za-z0-9\+\#\.]{2,}", f"{job.job_title} {job.description}")
    raw_tokens.extend(title_words)
    seen: set[str] = set()
    keywords: list[str] = []
    for token in raw_tokens:
        norm = token.lower()
        if norm and norm not in seen:
            seen.add(norm)
            keywords.append(token)
    return keywords


def build_baseline_snapshot(profile: CandidateProfile, user: User) -> dict[str, Any]:
    return {
        "full_name": profile.full_name or user.full_name or user.email.split("@")[0],
        "email": user.email,
        "phone": profile.phone,
        "location": profile.location,
        "linkedin_url": profile.linkedin_url,
        "portfolio_url": profile.portfolio_url,
        "current_job_title": profile.current_job_title,
        "summary": profile.summary or "",
        "technical_skills": list(profile.technical_skills or []),
        "soft_skills": list(profile.soft_skills or []),
        "employment_history": [dict(item) for item in (profile.employment_history or [])],
        "education": [dict(item) for item in (profile.education or [])],
        "projects": [dict(item) for item in (profile.projects or [])],
        "certifications": [dict(item) for item in (profile.certifications or [])],
        "section_order": list(DEFAULT_SECTION_ORDER),
    }


def _rank_skills_for_job(skills: list[str], job_text: str) -> tuple[list[str], list[str]]:
    lower_job = job_text.lower()
    matched: list[str] = []
    remaining: list[str] = []
    for skill in skills:
        if skill.lower() in lower_job:
            matched.append(skill)
        else:
            remaining.append(skill)
    return matched + remaining, matched


def _score_text_relevance(text: str, keywords: list[str]) -> list[str]:
    lower = text.lower()
    hits: list[str] = []
    seen: set[str] = set()
    for kw in keywords:
        kw_low = kw.lower()
        if len(kw_low) >= 2 and kw_low in lower and kw_low not in seen:
            seen.add(kw_low)
            hits.append(kw)
    return hits


def _build_tailored_summary(
    baseline: dict[str, Any],
    job: JobPosting,
    emphasized_keywords: list[str],
) -> str:
    base_summary = (baseline.get("summary") or "").strip()
    role_title = baseline.get("current_job_title") or "Candidate"
    top_skills = emphasized_keywords[:5] or (baseline.get("technical_skills") or [])[:5]
    skills_phrase = ", ".join(top_skills)

    if base_summary:
        if top_skills:
            return (
                f"{base_summary} Tailored for {job.job_title} at {job.company}, "
                f"highlighting verified expertise in {skills_phrase}."
            )
        return f"{base_summary} Focused on {job.job_title} at {job.company}."

    if skills_phrase:
        return (
            f"{role_title} targeting {job.job_title} at {job.company} "
            f"with verified experience in {skills_phrase}."
        )
    return f"{role_title} targeting {job.job_title} at {job.company}."


def _collect_baseline_years(baseline: dict[str, Any]) -> set[str]:
    years: set[str] = set()
    blob_parts = [baseline.get("summary") or ""]
    for emp in baseline.get("employment_history") or []:
        blob_parts.extend(
            [
                str(emp.get("start_date") or ""),
                str(emp.get("end_date") or ""),
                str(emp.get("description") or ""),
            ]
        )
    for edu in baseline.get("education") or []:
        blob_parts.extend([str(edu.get("start_year") or ""), str(edu.get("end_year") or "")])
    for cert in baseline.get("certifications") or []:
        blob_parts.append(str(cert.get("issued_date") or ""))
    for proj in baseline.get("projects") or []:
        blob_parts.append(str(proj.get("description") or ""))
    for match in re.findall(r"\b(19\d{2}|20\d{2})\b", " ".join(blob_parts)):
        years.add(match)
    return years


def validate_factual_consistency(
    baseline: dict[str, Any],
    tailored: dict[str, Any],
) -> dict[str, Any]:
    """Validate tailored claims, skills, certifications, and dates against verified profile."""
    rejected_claims: list[dict[str, str]] = []
    warnings: list[str] = []
    checked_items = 0

    # 1. Validate employment history entries & dates
    baseline_jobs = baseline.get("employment_history") or []
    baseline_job_index = {
        (
            _normalize_text(item.get("company")),
            _normalize_text(item.get("title")),
        ): item
        for item in baseline_jobs
    }

    for emp in tailored.get("employment_history") or []:
        checked_items += 1
        key = (_normalize_text(emp.get("company")), _normalize_text(emp.get("title")))
        matched = baseline_job_index.get(key)
        if not matched:
            rejected_claims.append(
                {
                    "category": "employment_history",
                    "claim": f"{emp.get('title', '')} at {emp.get('company', '')}".strip(),
                    "reason": "Employment entry does not exist in verified candidate profile.",
                }
            )
            continue

        if _normalize_text(emp.get("start_date")) != _normalize_text(matched.get("start_date")):
            rejected_claims.append(
                {
                    "category": "employment_date",
                    "claim": f"{emp.get('company')} start_date={emp.get('start_date')}",
                    "reason": (
                        f"Start date does not match verified record ({matched.get('start_date')})."
                    ),
                }
            )
        if _normalize_text(emp.get("end_date")) != _normalize_text(matched.get("end_date")):
            rejected_claims.append(
                {
                    "category": "employment_date",
                    "claim": f"{emp.get('company')} end_date={emp.get('end_date')}",
                    "reason": (
                        f"End date does not match verified record ({matched.get('end_date')})."
                    ),
                }
            )

    # 2. Validate technical & soft skills
    verified_skills = {
        _normalize_text(s)
        for s in (
            (baseline.get("technical_skills") or [])
            + (baseline.get("soft_skills") or [])
        )
        if s
    }
    for proj in baseline.get("projects") or []:
        for tech in proj.get("technologies") or []:
            verified_skills.add(_normalize_text(tech))

    for skill in (tailored.get("technical_skills") or []) + (tailored.get("soft_skills") or []):
        checked_items += 1
        if _normalize_text(skill) not in verified_skills:
            rejected_claims.append(
                {
                    "category": "skill",
                    "claim": skill,
                    "reason": "Skill is not present in verified candidate profile.",
                }
            )

    # 3. Validate certifications
    verified_certs = {
        _normalize_text(c.get("name")): c for c in (baseline.get("certifications") or [])
    }
    for cert in tailored.get("certifications") or []:
        checked_items += 1
        cert_key = _normalize_text(cert.get("name"))
        matched_cert = verified_certs.get(cert_key)
        if not matched_cert:
            rejected_claims.append(
                {
                    "category": "certification",
                    "claim": str(cert.get("name") or ""),
                    "reason": "Certification is not present in verified candidate profile.",
                }
            )
        elif _normalize_text(cert.get("issued_date")) != _normalize_text(
            matched_cert.get("issued_date")
        ):
            rejected_claims.append(
                {
                    "category": "certification_date",
                    "claim": f"{cert.get('name')} issued_date={cert.get('issued_date')}",
                    "reason": "Certification date does not match verified candidate profile.",
                }
            )

    # 4. Validate education
    verified_edu = {
        (_normalize_text(e.get("institution")), _normalize_text(e.get("degree"))): e
        for e in (baseline.get("education") or [])
    }
    for edu in tailored.get("education") or []:
        checked_items += 1
        edu_key = (_normalize_text(edu.get("institution")), _normalize_text(edu.get("degree")))
        matched_edu = verified_edu.get(edu_key)
        if not matched_edu:
            rejected_claims.append(
                {
                    "category": "education",
                    "claim": f"{edu.get('degree', '')} - {edu.get('institution', '')}".strip(),
                    "reason": "Education record is not present in verified candidate profile.",
                }
            )
        elif edu.get("start_year") != matched_edu.get("start_year") or edu.get(
            "end_year"
        ) != matched_edu.get("end_year"):
            rejected_claims.append(
                {
                    "category": "education_date",
                    "claim": (
                        f"{edu.get('institution')} ({edu.get('start_year')}-{edu.get('end_year')})"
                    ),
                    "reason": "Education years do not match verified candidate profile.",
                }
            )

    # 5. Validate projects
    verified_projects = {_normalize_text(p.get("name")) for p in (baseline.get("projects") or [])}
    for proj in tailored.get("projects") or []:
        checked_items += 1
        if _normalize_text(proj.get("name")) not in verified_projects:
            rejected_claims.append(
                {
                    "category": "project",
                    "claim": str(proj.get("name") or ""),
                    "reason": "Project is not present in verified candidate profile.",
                }
            )

    # 6. Scan tailored summary and bullets for unverified years
    baseline_years = _collect_baseline_years(baseline)
    generated_text_parts = [tailored.get("summary") or ""]
    for emp in tailored.get("employment_history") or []:
        generated_text_parts.append(str(emp.get("description") or ""))
    for year in re.findall(r"\b(19\d{2}|20\d{2})\b", " ".join(generated_text_parts)):
        checked_items += 1
        if year not in baseline_years:
            rejected_claims.append(
                {
                    "category": "unverified_year",
                    "claim": year,
                    "reason": f"Year {year} in generated text does not appear in verified profile.",
                }
            )

    if not baseline_jobs:
        warnings.append("Candidate profile has no employment history entries; summary/skills used.")

    return {
        "passed": len(rejected_claims) == 0,
        "checked_items": checked_items,
        "rejected_claims": rejected_claims,
        "warnings": warnings,
        "verified_entities": {
            "employment_count": len(baseline_jobs),
            "skills_count": len(verified_skills),
            "education_count": len(verified_edu),
            "certifications_count": len(verified_certs),
            "projects_count": len(verified_projects),
        },
    }


def _word_diff_tokens(baseline_text: str, tailored_text: str) -> list[dict[str, str]]:
    a = baseline_text.split()
    b = tailored_text.split()
    matcher = SequenceMatcher(None, a, b)
    tokens: list[dict[str, str]] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            tokens.append({"type": "equal", "text": " ".join(a[i1:i2])})
        elif tag == "delete":
            tokens.append({"type": "delete", "text": " ".join(a[i1:i2])})
        elif tag == "insert":
            tokens.append({"type": "insert", "text": " ".join(b[j1:j2])})
        elif tag == "replace":
            tokens.append({"type": "delete", "text": " ".join(a[i1:i2])})
            tokens.append({"type": "insert", "text": " ".join(b[j1:j2])})
    return tokens


def compute_resume_diff(
    baseline: dict[str, Any],
    tailored: dict[str, Any],
) -> dict[str, Any]:
    base_summary = baseline.get("summary") or ""
    tail_summary = tailored.get("summary") or ""
    base_order = list(baseline.get("section_order") or DEFAULT_SECTION_ORDER)
    tail_order = list(tailored.get("section_order") or DEFAULT_SECTION_ORDER)

    movements = []
    for idx, section in enumerate(tail_order):
        b_idx = base_order.index(section) if section in base_order else idx
        movements.append(
            {
                "section": section,
                "baseline_index": b_idx,
                "tailored_index": idx,
                "moved": b_idx != idx,
            }
        )

    base_tech = list(baseline.get("technical_skills") or [])
    tail_tech = list(tailored.get("technical_skills") or [])
    promoted_skills = [
        skill
        for idx, skill in enumerate(tail_tech)
        if skill in base_tech and idx < base_tech.index(skill)
    ]

    emphasized = list(tailored.get("emphasized_keywords") or [])
    experience_diffs = []
    base_jobs = baseline.get("employment_history") or []
    for emp in tailored.get("employment_history") or []:
        matched_base = next(
            (
                b
                for b in base_jobs
                if _normalize_text(b.get("company")) == _normalize_text(emp.get("company"))
                and _normalize_text(b.get("title")) == _normalize_text(emp.get("title"))
            ),
            {},
        )
        base_desc = matched_base.get("description") or ""
        tail_desc = emp.get("description") or ""
        kw_hits = _score_text_relevance(
            f"{emp.get('title', '')} {tail_desc}", emphasized
        )
        experience_diffs.append(
            {
                "company": emp.get("company") or "",
                "title": emp.get("title") or "",
                "matched_keywords": kw_hits,
                "baseline_description": base_desc,
                "tailored_description": tail_desc,
                "changed": base_desc != tail_desc,
            }
        )

    return {
        "summary_diff": {
            "baseline_summary": base_summary,
            "tailored_summary": tail_summary,
            "changed": base_summary.strip() != tail_summary.strip(),
            "tokens": _word_diff_tokens(base_summary, tail_summary),
        },
        "section_order_changes": {
            "baseline_order": base_order,
            "tailored_order": tail_order,
            "reordered": base_order != tail_order,
            "movements": movements,
        },
        "emphasized_keywords": emphasized,
        "skills_diff": {
            "baseline_technical_skills": base_tech,
            "tailored_technical_skills": tail_tech,
            "promoted_skills": promoted_skills,
            "baseline_soft_skills": list(baseline.get("soft_skills") or []),
            "tailored_soft_skills": list(tailored.get("soft_skills") or []),
        },
        "experience_diffs": experience_diffs,
    }


def tailor_resume_for_job(
    profile: CandidateProfile,
    user: User,
    job: JobPosting,
    template_id: str,
    proposed_overrides: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    if template_id not in RESUME_TEMPLATES:
        raise ValueError(f"Unsupported template_id: {template_id}")

    template = RESUME_TEMPLATES[template_id]
    baseline = build_baseline_snapshot(profile, user)
    job_text = f"{job.job_title}\n{job.description}\n{' '.join(job.requirements or [])}"
    job_keywords = _extract_job_keywords(job)

    tailored_tech, matched_tech = _rank_skills_for_job(baseline["technical_skills"], job_text)
    tailored_soft, matched_soft = _rank_skills_for_job(baseline["soft_skills"], job_text)
    emphasized_keywords = matched_tech + matched_soft

    # Order employment history by relevance while preserving verified dates/companies/titles
    scored_jobs: list[tuple[int, int, dict[str, Any]]] = []
    for idx, emp in enumerate(baseline["employment_history"]):
        blob = f"{emp.get('title', '')} {emp.get('description', '')}"
        hits = _score_text_relevance(blob, job_keywords)
        scored_jobs.append((len(hits), -idx, dict(emp)))
    scored_jobs.sort(reverse=True)
    tailored_jobs = [item[2] for item in scored_jobs]

    tailored_content: dict[str, Any] = {
        "full_name": baseline["full_name"],
        "email": baseline["email"],
        "phone": baseline["phone"],
        "location": baseline["location"],
        "linkedin_url": baseline["linkedin_url"],
        "portfolio_url": baseline["portfolio_url"],
        "current_job_title": baseline["current_job_title"],
        "template_id": template_id,
        "section_order": list(template["section_order"]),
        "summary": _build_tailored_summary(baseline, job, emphasized_keywords),
        "emphasized_keywords": emphasized_keywords,
        "technical_skills": tailored_tech,
        "soft_skills": tailored_soft,
        "employment_history": tailored_jobs,
        "projects": [dict(p) for p in baseline["projects"]],
        "education": [dict(e) for e in baseline["education"]],
        "certifications": [dict(c) for c in baseline["certifications"]],
    }

    if proposed_overrides:
        for key, value in proposed_overrides.items():
            if value is not None and key in tailored_content:
                tailored_content[key] = value

    validation_report = validate_factual_consistency(baseline, tailored_content)
    diff_summary = compute_resume_diff(baseline, tailored_content)
    return baseline, tailored_content, validation_report, diff_summary
