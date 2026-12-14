from app.models.job import JobPosting
from app.models.outreach import RecruiterContact
from app.models.profile import CandidateProfile

LINKEDIN_CONNECTION_NOTE_LIMIT = 300
LINKEDIN_FOLLOW_UP_LIMIT = 1500


def _first_name(full_name: str | None) -> str:
    if not full_name:
        return "there"
    parts = full_name.strip().split()
    return parts[0] if parts else "there"


def _truncate_cleanly(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    if limit <= 3:
        return text[:limit]
    cut = text[: limit - 3].rstrip()
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return f"{cut}..."


def generate_email_draft_content(
    *,
    profile: CandidateProfile | None,
    recruiter: RecruiterContact | None,
    job: JobPosting | None,
) -> tuple[str, str]:
    """Generate personalized outreach email subject and body without fabricating facts."""
    candidate_name = (profile.full_name if profile and profile.full_name else None) or "Candidate"
    candidate_title = (
        (profile.current_job_title if profile and profile.current_job_title else None)
        or (profile.target_roles[0] if profile and profile.target_roles else None)
        or "Software Professional"
    )
    skills = list(profile.technical_skills[:4]) if profile and profile.technical_skills else []
    skills_phrase = ", ".join(skills) if skills else "relevant engineering systems"

    recruiter_greeting = _first_name(recruiter.full_name) if recruiter else "Hiring Team"
    company = (
        (job.company if job else None)
        or (recruiter.company if recruiter else None)
        or "your team"
    )
    role_title = job.job_title if job else "open engineering opportunities"

    subject = f"Application & Introduction: {role_title} at {company} — {candidate_name}"

    body_lines = [
        f"Hi {recruiter_greeting},",
        "",
        (
            f"I hope you're doing well. I'm {candidate_name}, a {candidate_title} "
            f"with experience in {skills_phrase}."
        ),
        (
            f"I'm very interested in the {role_title} opportunity at {company} and "
            "have attached my tailored resume for your review."
        ),
        "",
        (
            "Would you be open to a brief conversation or sharing the best next steps "
            "with the hiring team?"
        ),
        "",
        "Thank you for your time,",
        candidate_name,
    ]
    return subject, "\n".join(body_lines)


def generate_linkedin_outreach_texts(
    *,
    profile: CandidateProfile | None,
    recruiter: RecruiterContact,
    job: JobPosting | None,
) -> tuple[str, str]:
    """Generate compliant LinkedIn connection note (<=300) and follow-up (<=1500)."""
    candidate_name = (profile.full_name if profile and profile.full_name else None) or "a candidate"
    skills = list(profile.technical_skills[:3]) if profile and profile.technical_skills else []
    skills_str = ", ".join(skills) if skills else "relevant technical skills"

    recruiter_first = _first_name(recruiter.full_name)
    company = job.company if job else recruiter.company
    role_title = job.job_title if job else "relevant roles"

    raw_note = (
        f"Hi {recruiter_first}, I'm {candidate_name}. I saw the {role_title} opening at {company} "
        f"and would love to connect given my background in {skills_str}. Thanks!"
    )
    connection_note = _truncate_cleanly(raw_note, LINKEDIN_CONNECTION_NOTE_LIMIT)

    raw_follow_up = (
        f"Hi {recruiter_first},\n\n"
        f"Thanks for connecting! I recently came across the {role_title} position at {company} "
        f"and wanted to reach out directly. My background includes {skills_str}, which aligns "
        f"closely with what {company} is building.\n\n"
        "If you're open to it, I'd appreciate any guidance on the team's hiring timeline or "
        "whether my profile could be a fit. Happy to share my tailored resume anytime.\n\n"
        f"Best regards,\n{candidate_name}"
    )
    follow_up_message = _truncate_cleanly(raw_follow_up, LINKEDIN_FOLLOW_UP_LIMIT)
    return connection_note, follow_up_message


def generate_follow_up_email_content(
    *,
    profile: CandidateProfile | None,
    recruiter: RecruiterContact | None,
    job: JobPosting | None,
    original_subject: str,
    recipient_name: str | None = None,
    business_days_waited: int = 5,
) -> tuple[str, str]:
    """Generate a polite follow-up email draft for non-responsive recruiter outreach."""
    candidate_name = (profile.full_name if profile and profile.full_name else None) or "Candidate"
    greeting_name = (
        _first_name(recipient_name)
        if recipient_name
        else (_first_name(recruiter.full_name) if recruiter else "there")
    )
    company = (
        (job.company if job else None)
        or (recruiter.company if recruiter else None)
        or "your team"
    )
    role_title = job.job_title if job else "the open role"
    subject = (
        original_subject
        if original_subject.lower().startswith("follow-up:")
        else f"Follow-up: {original_subject}"
    )

    body_lines = [
        f"Hi {greeting_name},",
        "",
        (
            f"I hope your week is going well. I wanted to kindly follow up on my note from "
            f"{business_days_waited} business days ago regarding the {role_title} opportunity "
            f"at {company}."
        ),
        (
            "I remain very interested in contributing to the team and would welcome a brief "
            "conversation whenever your schedule permits."
        ),
        "",
        "Best regards,",
        candidate_name,
    ]
    return subject, "\n".join(body_lines)
