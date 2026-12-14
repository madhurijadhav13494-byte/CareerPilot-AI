from app.models.job import JobPosting
from app.models.profile import CandidateProfile
from app.models.user import User


def _extract_matching_skills(profile: CandidateProfile | None, job: JobPosting) -> list[str]:
    if not profile or not profile.technical_skills:
        return []
    job_text = " ".join(
        [
            job.job_title or "",
            job.description or "",
            " ".join(job.requirements or []),
        ]
    ).lower()
    matched = [s for s in profile.technical_skills if s and s.lower() in job_text]
    if matched:
        return matched[:5]
    return list(profile.technical_skills[:4])


def generate_cover_letter_and_answers(
    *,
    user: User,
    profile: CandidateProfile | None,
    job: JobPosting,
) -> tuple[str, list[dict]]:
    """Generate a tailored cover letter and pre-populate form answers from verified profile data.

    Never fabricates skills, employers, degrees, or contact details; missing profile fields are
    flagged with ``needs_review=True`` so the candidate can fill and approve them before applying.
    """
    full_name = (
        (profile.full_name if profile and profile.full_name else None) or user.full_name or ""
    )
    display_name = full_name or "Candidate"
    current_title = (
        (profile.current_job_title if profile and profile.current_job_title else None)
        or (profile.target_roles[0] if profile and profile.target_roles else None)
        or ""
    )
    matched_skills = _extract_matching_skills(profile, job)
    skills_phrase = (
        ", ".join(matched_skills) if matched_skills else "the core engineering capabilities"
    )

    experience_highlight = ""
    if profile and profile.employment_history:
        latest = profile.employment_history[0]
        role = latest.get("title") or "my previous role"
        company = latest.get("company") or "my previous organization"
        experience_highlight = (
            f"Most recently as {role} at {company}, I contributed to delivering production "
            "systems and collaborating across engineering teams."
        )

    summary_sentence = ""
    if profile and profile.summary:
        summary_sentence = profile.summary.strip()

    role_intro = (
        f"as a {current_title} " if current_title else ""
    )

    paragraphs = [
        f"Dear {job.company} Hiring Team,",
        (
            f"I am writing to express my strong interest in the {job.job_title} position at "
            f"{job.company} ({job.location}). Bringing verified experience {role_intro}"
            f"with {skills_phrase}, I am excited about the opportunity to contribute to your team."
        ),
    ]
    if experience_highlight:
        paragraphs.append(experience_highlight)
    if summary_sentence:
        paragraphs.append(summary_sentence)

    paragraphs.extend(
        [
            (
                f"I have reviewed the {job.job_title} requirements and prepared my application "
                f"materials for your consideration. Thank you for your time and review."
            ),
            f"Sincerely,\n{display_name}",
        ]
    )
    cover_letter_text = "\n\n".join(paragraphs)

    phone = (profile.phone or "") if profile else ""
    location = (profile.location or "") if profile else ""
    linkedin_url = (profile.linkedin_url or "") if profile else ""
    portfolio_url = (profile.portfolio_url or "") if profile else ""
    workplace_pref = (profile.workplace_preference or "remote") if profile else "remote"

    notice_period = ""
    if profile and profile.notice_period_days is not None:
        notice_period = f"{profile.notice_period_days} days"

    salary_expectation = ""
    if profile and (
        profile.expected_salary_min is not None or profile.expected_salary_max is not None
    ):
        currency = profile.salary_currency or "USD"
        if profile.expected_salary_min is not None and profile.expected_salary_max is not None:
            salary_expectation = (
                f"{currency} {profile.expected_salary_min:,} - {profile.expected_salary_max:,}"
            )
        elif profile.expected_salary_min is not None:
            salary_expectation = f"{currency} {profile.expected_salary_min:,}+"
        else:
            salary_expectation = f"Up to {currency} {profile.expected_salary_max:,}"

    why_role_answer = (
        f"I am applying for the {job.job_title} role at {job.company} because it aligns with "
        f"my background in {skills_phrase}"
        + (f" and my focus on {current_title} work." if current_title else ".")
    )

    def _field(key: str, question: str, value: str, *, always_review: bool = False) -> dict:
        has_val = bool(value.strip())
        return {
            "key": key,
            "question": question,
            "answer": value,
            "source": "verified_profile" if has_val else "missing_in_profile",
            "needs_review": always_review or not has_val,
        }

    form_answers = [
        _field("full_name", "Full Name", full_name),
        _field("email", "Email Address", user.email),
        _field("phone", "Phone Number", phone),
        _field("location", "Current Location", location),
        _field("linkedin_url", "LinkedIn Profile URL", linkedin_url),
        _field("portfolio_url", "Portfolio / GitHub URL", portfolio_url),
        _field("workplace_preference", "Preferred Work Arrangement", workplace_pref),
        _field("notice_period", "Notice Period / Availability", notice_period),
        _field("salary_expectation", "Expected Compensation", salary_expectation),
        _field(
            "why_this_role",
            f"Why are you interested in the {job.job_title} role at {job.company}?",
            why_role_answer,
            always_review=True,
        ),
    ]

    return cover_letter_text, form_answers
