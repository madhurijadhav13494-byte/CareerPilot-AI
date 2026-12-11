from __future__ import annotations

import re
from datetime import datetime, timezone

from app.models.job import JobPosting
from app.models.profile import CandidateProfile
from app.schemas.job import (
    CompatibilityFactorBreakdown,
    JobCompatibilityResponse,
    SkillMatchDetail,
)

FACTOR_WEIGHTS: dict[str, float] = {
    "technical_skills": 0.45,
    "professional_experience": 0.25,
    "education_requirements": 0.15,
    "location_preferences": 0.15,
}

# Canonical skill display names keyed by normalized lowercase token
_CANONICAL_SKILLS: dict[str, str] = {
    "python": "Python",
    "fastapi": "FastAPI",
    "django": "Django",
    "flask": "Flask",
    "typescript": "TypeScript",
    "javascript": "JavaScript",
    "react": "React",
    "next.js": "Next.js",
    "nextjs": "Next.js",
    "node.js": "Node.js",
    "nodejs": "Node.js",
    "postgresql": "PostgreSQL",
    "postgres": "PostgreSQL",
    "sql": "SQL",
    "mysql": "MySQL",
    "mongodb": "MongoDB",
    "redis": "Redis",
    "docker": "Docker",
    "kubernetes": "Kubernetes",
    "k8s": "Kubernetes",
    "terraform": "Terraform",
    "aws": "AWS",
    "gcp": "GCP",
    "azure": "Azure",
    "ci/cd": "CI/CD",
    "github actions": "GitHub Actions",
    "git": "Git",
    "graphql": "GraphQL",
    "rest": "REST APIs",
    "rest api": "REST APIs",
    "rest apis": "REST APIs",
    "microservices": "Microservices",
    "go": "Go",
    "golang": "Go",
    "rust": "Rust",
    "java": "Java",
    "spring": "Spring",
    "c++": "C++",
    "c#": "C#",
    "linux": "Linux",
    "pytest": "Pytest",
    "playwright": "Playwright",
    "tailwind": "Tailwind CSS",
    "tailwindcss": "Tailwind CSS",
    "html": "HTML",
    "css": "CSS",
    "machine learning": "Machine Learning",
    "deep learning": "Deep Learning",
    "pytorch": "PyTorch",
    "tensorflow": "TensorFlow",
    "llm": "LLMs",
    "llms": "LLMs",
    "langchain": "LangChain",
    "nlp": "NLP",
    "data engineering": "Data Engineering",
    "etl": "ETL",
    "kafka": "Kafka",
    "spark": "Spark",
    "security": "Security",
    "oauth": "OAuth",
    "jwt": "JWT",
    "sqlalchemy": "SQLAlchemy",
    "alembic": "Alembic",
    "pydantic": "Pydantic",
    "celery": "Celery",
    "prometheus": "Prometheus",
    "grafana": "Grafana",
}

# Adjacency / partial-match graph (canonical lowercase -> related canonical lowercase set)
_RELATED_SKILLS: dict[str, set[str]] = {
    "fastapi": {"python", "django", "flask", "rest apis", "pydantic"},
    "django": {"python", "fastapi", "flask", "rest apis"},
    "flask": {"python", "fastapi", "django", "rest apis"},
    "python": {"fastapi", "django", "flask", "pytorch", "tensorflow", "pytest"},
    "typescript": {"javascript", "react", "next.js", "node.js"},
    "javascript": {"typescript", "react", "next.js", "node.js"},
    "react": {"next.js", "typescript", "javascript", "tailwind css"},
    "next.js": {"react", "typescript", "javascript", "tailwind css"},
    "node.js": {"javascript", "typescript", "rest apis"},
    "postgresql": {"sql", "mysql", "sqlalchemy"},
    "mysql": {"sql", "postgresql", "sqlalchemy"},
    "sql": {"postgresql", "mysql", "sqlalchemy"},
    "sqlalchemy": {"postgresql", "sql", "alembic", "python"},
    "kubernetes": {"docker", "terraform", "aws", "gcp", "azure", "linux"},
    "docker": {"kubernetes", "linux", "ci/cd"},
    "aws": {"gcp", "azure", "terraform", "docker", "kubernetes"},
    "gcp": {"aws", "azure", "terraform", "docker", "kubernetes"},
    "azure": {"aws", "gcp", "terraform", "docker", "kubernetes"},
    "terraform": {"aws", "gcp", "azure", "kubernetes", "ci/cd"},
    "ci/cd": {"github actions", "docker", "pytest"},
    "github actions": {"ci/cd", "git"},
    "pytorch": {"tensorflow", "machine learning", "deep learning", "python"},
    "tensorflow": {"pytorch", "machine learning", "deep learning", "python"},
    "machine learning": {"pytorch", "tensorflow", "deep learning", "llms", "nlp"},
    "llms": {"langchain", "nlp", "machine learning", "python"},
    "langchain": {"llms", "python", "nlp"},
    "rest apis": {"graphql", "fastapi", "django", "node.js"},
    "graphql": {"rest apis", "typescript"},
    "redis": {"postgresql", "microservices"},
    "microservices": {"docker", "kubernetes", "rest apis", "kafka"},
    "kafka": {"etl", "data engineering", "microservices"},
    "etl": {"data engineering", "sql", "python", "spark"},
    "prometheus": {"grafana", "kubernetes"},
    "grafana": {"prometheus"},
}

_EXPERIENCE_RANK: dict[str, int] = {
    "entry": 1,
    "mid": 2,
    "senior": 3,
    "lead": 4,
}

_DEGREE_RANK: dict[str, int] = {
    "phd": 4,
    "doctorate": 4,
    "master": 3,
    "ms": 3,
    "m.s.": 3,
    "msc": 3,
    "mba": 3,
    "bachelor": 2,
    "bs": 2,
    "b.s.": 2,
    "ba": 2,
    "b.a.": 2,
    "btech": 2,
    "b.tech": 2,
    "b.e.": 2,
    "associate": 1,
    "diploma": 1,
    "bootcamp": 1,
}

_SKILL_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(
            rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])",
            re.IGNORECASE,
        ),
        canonical,
    )
    for alias, canonical in sorted(_CANONICAL_SKILLS.items(), key=lambda kv: -len(kv[0]))
]


def _normalize_skill_name(raw: str) -> str:
    cleaned = raw.strip().lower()
    if cleaned in _CANONICAL_SKILLS:
        return _CANONICAL_SKILLS[cleaned]
    return raw.strip()


def _extract_skills_from_text(text: str) -> list[str]:
    if not text:
        return []
    found: list[str] = []
    seen: set[str] = set()
    for pattern, canonical in _SKILL_PATTERNS:
        if pattern.search(text):
            key = canonical.lower()
            if key not in seen:
                seen.add(key)
                found.append(canonical)
    return found


def _extract_job_competencies(job: JobPosting) -> list[str]:
    """Extract canonical skills and concise requirement competencies from a job posting."""
    competencies: list[str] = []
    seen: set[str] = set()

    combined_text = "\n".join(
        [job.job_title or "", job.description or "", *(job.requirements or [])]
    )
    for skill in _extract_skills_from_text(combined_text):
        key = skill.lower()
        if key not in seen:
            seen.add(key)
            competencies.append(skill)

    # Also include short explicit requirement items that don't duplicate already extracted skills
    for req in job.requirements or []:
        req_clean = str(req).strip()
        if not req_clean:
            continue
        req_skills = _extract_skills_from_text(req_clean)
        if not req_skills and len(req_clean) <= 60:
            key = req_clean.lower()
            if key not in seen:
                seen.add(key)
                competencies.append(req_clean)

    return competencies


def _extract_candidate_skills(profile: CandidateProfile) -> tuple[dict[str, str], bool]:
    """Return mapping of canonical_lower -> source and whether skills are populated."""
    skills: dict[str, str] = {}

    def _add(raw_skill: str, source: str) -> None:
        canonical = _normalize_skill_name(raw_skill)
        key = canonical.lower()
        if key and key not in skills:
            skills[key] = source

    for s in profile.technical_skills or []:
        if str(s).strip():
            _add(str(s), "profile technical_skills")

    for s in profile.soft_skills or []:
        if str(s).strip():
            _add(str(s), "profile soft_skills")

    for proj in profile.projects or []:
        if isinstance(proj, dict):
            for tech in proj.get("technologies") or []:
                if str(tech).strip():
                    _add(str(tech), f"project '{proj.get('name', 'unnamed')}'")
            for extracted in _extract_skills_from_text(str(proj.get("description") or "")):
                _add(extracted, f"project '{proj.get('name', 'unnamed')}'")

    for cert in profile.certifications or []:
        if isinstance(cert, dict):
            for extracted in _extract_skills_from_text(str(cert.get("name") or "")):
                _add(extracted, f"certification '{cert.get('name', '')}'")

    for emp in profile.employment_history or []:
        if isinstance(emp, dict):
            emp_text = f"{emp.get('title', '')} {emp.get('description', '')}"
            for extracted in _extract_skills_from_text(emp_text):
                _add(extracted, f"employment at {emp.get('company', 'company')}")

    if profile.summary:
        for extracted in _extract_skills_from_text(profile.summary):
            _add(extracted, "profile summary")

    is_populated = len(skills) > 0
    return skills, is_populated


def _evaluate_skills(
    profile: CandidateProfile,
    job: JobPosting,
    unpopulated_fields: list[str],
) -> tuple[
    CompatibilityFactorBreakdown,
    list[str],
    list[str],
    list[str],
    list[SkillMatchDetail],
]:
    job_competencies = _extract_job_competencies(job)
    candidate_skills, is_populated = _extract_candidate_skills(profile)
    weight = FACTOR_WEIGHTS["technical_skills"]

    if not is_populated:
        unpopulated_fields.append("technical_skills")
        details = [
            SkillMatchDetail(
                skill=comp,
                status="unmentioned",
                evidence="Profile technical skills are not yet populated",
            )
            for comp in job_competencies
        ]
        factor = CompatibilityFactorBreakdown(
            factor="technical_skills",
            label="Technical Skills",
            weight=weight,
            score=50,
            weighted_score=round(50 * weight, 2),
            status="not_provided",
            explanation=(
                "Technical skills are not yet populated in your profile; job competencies "
                "are listed as unmentioned rather than missing skills."
            ),
        )
        return factor, [], [], list(job_competencies), details

    matched: list[str] = []
    partial: list[str] = []
    unmentioned: list[str] = []
    details: list[SkillMatchDetail] = []

    for comp in job_competencies:
        comp_key = comp.lower()
        if comp_key in candidate_skills:
            matched.append(comp)
            details.append(
                SkillMatchDetail(
                    skill=comp,
                    status="matched",
                    evidence=f"Found in {candidate_skills[comp_key]}",
                )
            )
            continue

        # Check adjacency / partial match
        related_keys = _RELATED_SKILLS.get(comp_key, set())
        overlap = [rk for rk in related_keys if rk in candidate_skills]
        if overlap:
            related_display = _CANONICAL_SKILLS.get(overlap[0], overlap[0].title())
            partial.append(comp)
            details.append(
                SkillMatchDetail(
                    skill=comp,
                    status="partial",
                    evidence=(
                        f"Related skill {related_display} found in "
                        f"{candidate_skills[overlap[0]]}"
                    ),
                )
            )
        else:
            unmentioned.append(comp)
            details.append(
                SkillMatchDetail(
                    skill=comp,
                    status="unmentioned",
                    evidence="Not mentioned in current profile",
                )
            )

    if not job_competencies:
        score = 80
        status = "matched"
        explanation = (
            "Job posting lists no specific technical skill keywords; baseline match applied."
        )
    else:
        raw = (len(matched) + 0.5 * len(partial)) / len(job_competencies) * 100.0
        score = max(0, min(100, round(raw)))
        if score >= 75:
            status = "matched"
        elif score >= 40:
            status = "partial"
        else:
            status = "gap"
        explanation = (
            f"Matched {len(matched)} and partially matched {len(partial)} of "
            f"{len(job_competencies)} identified competencies."
        )

    factor = CompatibilityFactorBreakdown(
        factor="technical_skills",
        label="Technical Skills",
        weight=weight,
        score=score,
        weighted_score=round(score * weight, 2),
        status=status,
        explanation=explanation,
    )
    return factor, matched, partial, unmentioned, details


def _infer_candidate_experience_level(profile: CandidateProfile) -> str | None:
    if profile.experience_level and profile.experience_level.strip().lower() in _EXPERIENCE_RANK:
        return profile.experience_level.strip().lower()

    title = (profile.current_job_title or "").lower()
    if any(tok in title for tok in ("staff", "principal", "lead", "director", "architect")):
        return "lead"
    if any(tok in title for tok in ("senior", "sr.", "sr ")):
        return "senior"
    if any(tok in title for tok in ("junior", "jr.", "entry", "intern", "associate")):
        return "entry"

    history = profile.employment_history or []
    if len(history) >= 3:
        return "senior"
    if len(history) == 2:
        return "mid"
    if len(history) == 1:
        return "entry"
    return None


def _evaluate_experience(
    profile: CandidateProfile,
    job: JobPosting,
    unpopulated_fields: list[str],
) -> CompatibilityFactorBreakdown:
    weight = FACTOR_WEIGHTS["professional_experience"]
    cand_level = _infer_candidate_experience_level(profile)
    job_level = (job.experience_level or "mid").lower()

    if cand_level is None:
        unpopulated_fields.append("experience_level")
        return CompatibilityFactorBreakdown(
            factor="professional_experience",
            label="Professional Experience",
            weight=weight,
            score=50,
            weighted_score=round(50 * weight, 2),
            status="not_provided",
            explanation=(
                "Experience level and employment history are not populated in your profile; "
                "treated neutrally."
            ),
        )

    cand_rank = _EXPERIENCE_RANK.get(cand_level, 2)
    job_rank = _EXPERIENCE_RANK.get(job_level, 2)
    diff = cand_rank - job_rank

    if diff >= 0:
        score = 100
        status = "matched"
        explanation = (
            f"Candidate experience ({cand_level}) meets or exceeds "
            f"the {job_level} level requirement."
        )
    elif diff == -1:
        score = 65
        status = "partial"
        explanation = (
            f"Candidate experience ({cand_level}) is one tier below the {job_level} level target."
        )
    else:
        score = 30
        status = "gap"
        explanation = (
            f"Candidate experience ({cand_level}) is significantly below "
            f"the {job_level} level target."
        )

    # Small alignment check with target roles or current job title
    role_texts = [t.lower() for t in (profile.target_roles or []) if str(t).strip()]
    if profile.current_job_title:
        role_texts.append(profile.current_job_title.lower())
    job_title_l = (job.job_title or "").lower()
    if role_texts and any(rt in job_title_l or job_title_l in rt for rt in role_texts):
        score = min(100, score + 10) if score < 100 else 100

    return CompatibilityFactorBreakdown(
        factor="professional_experience",
        label="Professional Experience",
        weight=weight,
        score=score,
        weighted_score=round(score * weight, 2),
        status=status,
        explanation=explanation,
    )


def _detect_job_degree_requirement(job: JobPosting) -> int:
    text = " ".join([job.description or "", *(job.requirements or [])]).lower()
    if any(tok in text for tok in ("phd", "ph.d", "doctorate")):
        return 4
    if any(tok in text for tok in ("master's", "masters", "m.s.", "msc", "graduate degree")):
        return 3
    if any(
        tok in text
        for tok in (
            "bachelor",
            "b.s.",
            "b.a.",
            "bs in ",
            "ba in ",
            "undergraduate degree",
            "degree in computer science",
            "cs degree",
        )
    ):
        return 2
    return 0


def _evaluate_education(
    profile: CandidateProfile,
    job: JobPosting,
    unpopulated_fields: list[str],
) -> CompatibilityFactorBreakdown:
    weight = FACTOR_WEIGHTS["education_requirements"]
    required_rank = _detect_job_degree_requirement(job)

    if required_rank == 0:
        return CompatibilityFactorBreakdown(
            factor="education_requirements",
            label="Education Requirements",
            weight=weight,
            score=100,
            weighted_score=round(100 * weight, 2),
            status="matched",
            explanation="No specific formal degree requirement is specified in this job posting.",
        )

    education_items = profile.education or []
    if not education_items:
        unpopulated_fields.append("education")
        return CompatibilityFactorBreakdown(
            factor="education_requirements",
            label="Education Requirements",
            weight=weight,
            score=50,
            weighted_score=round(50 * weight, 2),
            status="not_provided",
            explanation=(
                "Education history is not populated in your profile; not penalized as a "
                "missing qualification."
            ),
        )

    max_cand_rank = 0
    for item in education_items:
        if isinstance(item, dict):
            deg = str(item.get("degree") or "").lower()
            for token, rank in _DEGREE_RANK.items():
                if token in deg:
                    max_cand_rank = max(max_cand_rank, rank)

    if max_cand_rank >= required_rank:
        score = 100
        status = "matched"
        explanation = "Candidate education meets or exceeds the job's degree requirement."
    elif max_cand_rank == required_rank - 1:
        score = 65
        status = "partial"
        explanation = "Candidate education partially aligns with the requested degree level."
    else:
        score = 35
        status = "gap"
        explanation = "Job specifies a higher formal degree requirement than currently listed."

    return CompatibilityFactorBreakdown(
        factor="education_requirements",
        label="Education Requirements",
        weight=weight,
        score=score,
        weighted_score=round(score * weight, 2),
        status=status,
        explanation=explanation,
    )


def _evaluate_location(
    profile: CandidateProfile,
    job: JobPosting,
    unpopulated_fields: list[str],
) -> CompatibilityFactorBreakdown:
    weight = FACTOR_WEIGHTS["location_preferences"]
    job_workplace = (job.workplace_type or "remote").lower()
    cand_workplace = (profile.workplace_preference or "remote").lower()
    cand_location = (profile.location or "").strip()
    job_location = (job.location or "").strip()

    if not cand_location and job_workplace != "remote":
        unpopulated_fields.append("location")

    if job_workplace == "remote" and cand_workplace == "remote":
        return CompatibilityFactorBreakdown(
            factor="location_preferences",
            label="Location & Workplace Preferences",
            weight=weight,
            score=100,
            weighted_score=round(100 * weight, 2),
            status="matched",
            explanation="Remote job matches your remote workplace preference.",
        )

    location_match = False
    if cand_location and job_location:
        cand_tokens = {t.strip().lower() for t in re.split(r"[,/]+", cand_location) if t.strip()}
        job_tokens = {t.strip().lower() for t in re.split(r"[,/]+", job_location) if t.strip()}
        if cand_tokens & job_tokens or cand_location.lower() in job_location.lower():
            location_match = True

    if job_workplace == cand_workplace:
        if location_match or job_workplace == "remote":
            score = 100
            status = "matched"
            explanation = (
                f"Workplace ({job_workplace}) and location ({job_location}) "
                "align with your preferences."
            )
        elif not cand_location:
            score = 75
            status = "partial"
            explanation = f"Workplace ({job_workplace}) matches; profile location is not populated."
        else:
            score = 60
            status = "partial"
            explanation = (
                f"Workplace ({job_workplace}) matches, but job location "
                f"({job_location}) differs from {cand_location}."
            )
    elif job_workplace == "remote" and cand_workplace == "hybrid":
        score = 80
        status = "matched"
        explanation = "Fully remote role is compatible with your hybrid workplace preference."
    elif job_workplace == "hybrid" and cand_workplace == "remote":
        score = 50 if location_match else 35
        status = "partial" if location_match else "gap"
        explanation = f"Hybrid role in {job_location} differs from your remote preference."
    else:
        score = 65 if location_match else 30
        status = "partial" if location_match else "gap"
        explanation = (
            f"Job workplace ({job_workplace} in {job_location}) differs from your "
            f"{cand_workplace} preference."
        )

    return CompatibilityFactorBreakdown(
        factor="location_preferences",
        label="Location & Workplace Preferences",
        weight=weight,
        score=score,
        weighted_score=round(score * weight, 2),
        status=status,
        explanation=explanation,
    )


def evaluate_job_compatibility(
    profile: CandidateProfile,
    job: JobPosting,
) -> JobCompatibilityResponse:
    """Compute an explainable weighted compatibility score and competency breakdown."""
    unpopulated_fields: list[str] = []

    skills_factor, matched, partial, unmentioned, skill_details = _evaluate_skills(
        profile, job, unpopulated_fields
    )
    exp_factor = _evaluate_experience(profile, job, unpopulated_fields)
    edu_factor = _evaluate_education(profile, job, unpopulated_fields)
    loc_factor = _evaluate_location(profile, job, unpopulated_fields)

    factors = [skills_factor, exp_factor, edu_factor, loc_factor]
    overall_score = max(0, min(100, round(sum(f.weighted_score for f in factors))))

    if overall_score >= 80:
        match_tier = "strong"
    elif overall_score >= 60:
        match_tier = "good"
    elif overall_score >= 40:
        match_tier = "moderate"
    else:
        match_tier = "low"

    summary_parts = [f"{overall_score}% overall compatibility ({match_tier} match)."]
    if matched:
        summary_parts.append(f"Matched skills: {', '.join(matched[:4])}.")
    if partial:
        summary_parts.append(f"Partial matches: {', '.join(partial[:3])}.")
    if unpopulated_fields:
        summary_parts.append(
            f"Unpopulated profile fields treated neutrally: {', '.join(unpopulated_fields)}."
        )

    return JobCompatibilityResponse(
        job_id=job.id,
        job_title=job.job_title,
        company=job.company,
        overall_score=overall_score,
        match_tier=match_tier,
        summary=" ".join(summary_parts),
        factors=factors,
        matched_skills=matched,
        partially_matched_skills=partial,
        unmentioned_competencies=unmentioned,
        skill_details=skill_details,
        unpopulated_profile_fields=unpopulated_fields,
        evaluated_at=datetime.now(timezone.utc),
    )
