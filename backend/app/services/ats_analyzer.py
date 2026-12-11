import re
from typing import Any

ACTION_VERBS = {
    "built",
    "designed",
    "developed",
    "led",
    "architected",
    "implemented",
    "improved",
    "reduced",
    "increased",
    "launched",
    "managed",
    "created",
    "automated",
    "optimized",
    "delivered",
}


def analyze_ats_quality(raw_text: str, parsed_data: dict[str, Any]) -> dict[str, Any]:
    """Evaluate ATS readability, structural completeness, formatting, and keyword presentation."""
    contact = parsed_data.get("contact") or {}
    employment = parsed_data.get("employment_history") or []
    education = parsed_data.get("education") or []
    skills = parsed_data.get("technical_skills") or []
    projects = parsed_data.get("projects") or []
    summary = parsed_data.get("summary")

    missing_sections: list[str] = []
    formatting_issues: list[str] = []
    recommendations: list[str] = []

    # 1. Contact & Header completeness (20 pts)
    contact_score = 0
    if contact.get("email"):
        contact_score += 8
    else:
        missing_sections.append("contact_email")
        recommendations.append("Include a clear, plain-text email address in the top header.")
    if contact.get("phone"):
        contact_score += 6
    else:
        recommendations.append("Add a phone number so recruiters and ATS parsers can contact you.")
    if contact.get("full_name"):
        contact_score += 6

    # 2. Structural completeness (35 pts)
    structure_score = 0
    if summary:
        structure_score += 5
    else:
        missing_sections.append("summary")
        recommendations.append(
            "Add a concise Professional Summary section targeting your desired role."
        )

    if employment:
        structure_score += 15
    else:
        missing_sections.append("experience")
        recommendations.append("Add a clearly labeled 'Experience' or 'Work History' section.")

    if education:
        structure_score += 8
    else:
        missing_sections.append("education")
        recommendations.append(
            "Include an 'Education' section with degree, institution, and graduation year."
        )

    if skills:
        structure_score += 7
    else:
        missing_sections.append("skills")
        recommendations.append(
            "Add a dedicated 'Skills' section listing core technical competencies."
        )

    # 3. Formatting consistency (25 pts)
    words = re.findall(r"\b\w+\b", raw_text)
    word_count = len(words)
    bullet_lines = [
        line for line in raw_text.splitlines() if line.strip().startswith(("•", "-", "*"))
    ]
    pipe_heavy_lines = [line for line in raw_text.splitlines() if line.count("|") >= 3]

    formatting_score = 25
    if word_count < 120:
        formatting_score -= 10
        formatting_issues.append(
            "Resume text is very short (< 120 words); may lack sufficient detail."
        )
        recommendations.append(
            "Expand experience bullet points with concrete responsibilities and outcomes."
        )
    elif word_count > 1500:
        formatting_score -= 5
        formatting_issues.append("Resume exceeds 1,500 words; consider tightening to 1-2 pages.")
        recommendations.append("Trim older or redundant bullet points to keep the resume concise.")

    if not bullet_lines:
        formatting_score -= 8
        formatting_issues.append(
            "No standard bullet points detected; ATS parsers prefer clear bullet lists."
        )
        recommendations.append(
            "Use standard bullet points (• or -) for accomplishments under each role."
        )

    if pipe_heavy_lines:
        formatting_score -= 7
        formatting_issues.append(
            "Multi-column or table-like pipe formatting detected, "
            "which can scramble ATS reading order."
        )
        recommendations.append("Use a single-column layout instead of multi-column tables.")

    formatting_score = max(0, formatting_score)

    # 4. Keyword presentation & quantified impact (20 pts)
    lower_words = {w.lower() for w in words}
    matched_verbs = sorted(ACTION_VERBS.intersection(lower_words))
    metrics_matches = re.findall(r"\b\d+(?:%|\+|x|k|M)?\b", raw_text)

    keyword_score = 0
    if len(skills) >= 5:
        keyword_score += 8
    elif skills:
        keyword_score += 4
    else:
        recommendations.append("Include at least 5-10 role-relevant technical keywords.")

    if len(matched_verbs) >= 3:
        keyword_score += 6
    elif matched_verbs:
        keyword_score += 3
    else:
        recommendations.append(
            "Start experience bullets with strong action verbs (e.g., Built, Led, Optimized)."
        )

    if len(metrics_matches) >= 3:
        keyword_score += 6
    elif metrics_matches:
        keyword_score += 3
    else:
        recommendations.append(
            "Quantify impact with numbers, percentages, or scale metrics "
            "(e.g., 'Reduced latency by 35%')."
        )

    total_score = max(
        0, min(100, contact_score + structure_score + formatting_score + keyword_score)
    )
    if total_score >= 85:
        grade = "A"
    elif total_score >= 70:
        grade = "B"
    elif total_score >= 50:
        grade = "C"
    else:
        grade = "D"

    return {
        "score": total_score,
        "grade": grade,
        "word_count": word_count,
        "section_scores": {
            "contact_info": contact_score,
            "structural_completeness": structure_score,
            "formatting_consistency": formatting_score,
            "keyword_presentation": keyword_score,
        },
        "detected_sections": parsed_data.get("detected_sections") or [],
        "missing_sections": missing_sections,
        "formatting_issues": formatting_issues,
        "keyword_presentation": {
            "skill_count": len(skills),
            "action_verbs_found": matched_verbs,
            "quantified_metrics_count": len(metrics_matches),
            "has_projects": bool(projects),
        },
        "recommendations": recommendations,
    }
