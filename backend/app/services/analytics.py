import uuid
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.application import (
    APPLICATION_STATUS_ORDER,
    ApplicationActivity,
    ApplicationStatus,
    JobApplication,
)
from app.models.job import JobPosting, JobSourceProvider
from app.models.outreach import (
    LinkedInOutreachDraft,
    OutreachEmailDraft,
    OutreachEmailStatus,
)
from app.models.profile import CandidateProfile
from app.schemas.analytics import (
    AnalyticsDashboardResponse,
    AnalyticsRecommendation,
    AnalyticsSummary,
    OutreachChannelMetric,
    OutreachMetrics,
    PipelineFunnelStage,
    RolePerformanceItem,
    SkillPerformanceItem,
    SourceEfficacyItem,
    StatusBreakdownItem,
)

SOURCE_LABELS: dict[str, str] = {
    JobSourceProvider.ADZUNA.value: "Adzuna",
    JobSourceProvider.GREENHOUSE.value: "Greenhouse",
    JobSourceProvider.LEVER.value: "Lever",
    JobSourceProvider.AUTHORIZED_FEED.value: "Authorized Feed",
}

READY_OR_BEYOND_STATUSES = {
    ApplicationStatus.READY_TO_APPLY.value,
    ApplicationStatus.APPLIED.value,
    ApplicationStatus.RECRUITER_CONTACTED.value,
    ApplicationStatus.FOLLOW_UP_REQUIRED.value,
    ApplicationStatus.RESPONSE_RECEIVED.value,
    ApplicationStatus.INTERVIEW_SCHEDULED.value,
    ApplicationStatus.INTERVIEW_COMPLETED.value,
    ApplicationStatus.OFFER_RECEIVED.value,
    ApplicationStatus.REJECTED.value,
}

APPLIED_OR_BEYOND_STATUSES = {
    ApplicationStatus.APPLIED.value,
    ApplicationStatus.RECRUITER_CONTACTED.value,
    ApplicationStatus.FOLLOW_UP_REQUIRED.value,
    ApplicationStatus.RESPONSE_RECEIVED.value,
    ApplicationStatus.INTERVIEW_SCHEDULED.value,
    ApplicationStatus.INTERVIEW_COMPLETED.value,
    ApplicationStatus.OFFER_RECEIVED.value,
    ApplicationStatus.REJECTED.value,
}

RESPONSE_OR_BEYOND_STATUSES = {
    ApplicationStatus.RESPONSE_RECEIVED.value,
    ApplicationStatus.INTERVIEW_SCHEDULED.value,
    ApplicationStatus.INTERVIEW_COMPLETED.value,
    ApplicationStatus.OFFER_RECEIVED.value,
}

INTERVIEW_OR_BEYOND_STATUSES = {
    ApplicationStatus.INTERVIEW_SCHEDULED.value,
    ApplicationStatus.INTERVIEW_COMPLETED.value,
    ApplicationStatus.OFFER_RECEIVED.value,
}


def _pct(numerator: int, denominator: int) -> float:
    if denominator <= 0:
        return 0.0
    return round((numerator / denominator) * 100.0, 1)


def _format_source_label(provider: str) -> str:
    return SOURCE_LABELS.get(provider, provider.replace("_", " ").title())


def _reached_statuses_by_application(
    db: Session, user_id: uuid.UUID, applications: list[JobApplication]
) -> dict[uuid.UUID, set[str]]:
    """Collect all statuses each application has occupied via current state or activity log."""
    reached: dict[uuid.UUID, set[str]] = {app.id: {app.status} for app in applications}
    if not applications:
        return reached

    app_ids = [app.id for app in applications]
    activities = (
        db.query(ApplicationActivity)
        .filter(
            ApplicationActivity.user_id == user_id,
            ApplicationActivity.application_id.in_(app_ids),
        )
        .all()
    )
    for act in activities:
        bucket = reached.setdefault(act.application_id, set())
        if act.from_status:
            bucket.add(act.from_status)
        if act.to_status:
            bucket.add(act.to_status)

    for app in applications:
        bucket = reached[app.id]
        if app.applied_at is not None:
            bucket.add(ApplicationStatus.APPLIED.value)
        if app.interview_at is not None:
            bucket.add(ApplicationStatus.INTERVIEW_SCHEDULED.value)
    return reached


def _build_pipeline_funnel(
    total_apps: int,
    ready_count: int,
    applied_count: int,
    response_count: int,
    interview_count: int,
    offer_count: int,
) -> list[PipelineFunnelStage]:
    base = total_apps if total_apps > 0 else 1
    stages = [
        ("Tracked", total_apps, 100.0 if total_apps > 0 else 0.0),
        ("Ready to Apply", ready_count, _pct(ready_count, base)),
        ("Applied", applied_count, _pct(applied_count, base)),
        ("Recruiter Response", response_count, _pct(response_count, max(applied_count, 1))),
        ("Interview", interview_count, _pct(interview_count, max(applied_count, 1))),
        ("Offer", offer_count, _pct(offer_count, max(interview_count, 1))),
    ]
    return [
        PipelineFunnelStage(stage=name, count=count, conversion_rate=rate)
        for name, count, rate in stages
    ]


def _build_outreach_metrics(
    emails: list[OutreachEmailDraft],
    linkedin_drafts: list[LinkedInOutreachDraft],
    applied_count: int,
    crm_response_count: int,
) -> OutreachMetrics:
    email_sent = [e for e in emails if e.status == OutreachEmailStatus.APPROVED_SENT.value]
    email_replied = [e for e in email_sent if e.reply_detected_at is not None]
    email_failed = [e for e in emails if e.status == OutreachEmailStatus.FAILED.value]
    follow_ups_sent = [e for e in email_sent if e.is_follow_up]
    linkedin_copied = sum(1 for d in linkedin_drafts if d.copied_count > 0)

    email_rate = _pct(len(email_replied), len(email_sent))
    crm_rate = _pct(crm_response_count, applied_count)
    overall_response_rate = email_rate if email_sent else crm_rate

    channel_breakdown = [
        OutreachChannelMetric(
            channel="Gmail Outreach",
            sent=len(email_sent),
            responses=len(email_replied),
            response_rate=email_rate,
        ),
        OutreachChannelMetric(
            channel="LinkedIn Outreach",
            sent=linkedin_copied,
            responses=0,
            response_rate=0.0,
        ),
        OutreachChannelMetric(
            channel="Direct Applications",
            sent=applied_count,
            responses=crm_response_count,
            response_rate=crm_rate,
        ),
    ]

    return OutreachMetrics(
        email_drafts_total=len(emails),
        email_sent=len(email_sent),
        email_replied=len(email_replied),
        email_failed=len(email_failed),
        follow_ups_sent=len(follow_ups_sent),
        linkedin_drafts_total=len(linkedin_drafts),
        linkedin_copied=linkedin_copied,
        response_rate=overall_response_rate,
        channel_breakdown=channel_breakdown,
    )


def _build_recommendations(
    profile: CandidateProfile | None,
    summary: AnalyticsSummary,
    source_efficacy: list[SourceEfficacyItem],
    role_performance: list[RolePerformanceItem],
    skill_performance: list[SkillPerformanceItem],
) -> list[AnalyticsRecommendation]:
    recommendations: list[AnalyticsRecommendation] = []

    top_role = max(
        role_performance,
        key=lambda r: (r.conversion_rate, r.interview_count, r.applications_count),
        default=None,
    )
    if top_role and top_role.applications_count > 0:
        recommendations.append(
            AnalyticsRecommendation(
                id="rec-top-role",
                category="High-Performing Role",
                title=f"Double down on {top_role.role} opportunities",
                rationale=(
                    f"{top_role.role} leads your pipeline with a {top_role.conversion_rate}% "
                    f"applied-to-interview rate across {top_role.applications_count} "
                    "tracked applications."
                ),
                priority="high",
                action_label="Browse Matching Roles",
                action_href="/jobs",
            )
        )
    elif profile and profile.target_roles:
        recommendations.append(
            AnalyticsRecommendation(
                id="rec-target-role",
                category="High-Performing Role",
                title=f"Start tracking {profile.target_roles[0]} applications",
                rationale=(
                    f"Your profile targets {profile.target_roles[0]}. Tracking applications "
                    "in the CRM unlocks role-level conversion benchmarks."
                ),
                priority="medium",
                action_label="Explore Jobs",
                action_href="/jobs",
            )
        )

    missing_high_demand_skills = [s for s in skill_performance if not s.in_candidate_profile]
    top_profile_skills = [s for s in skill_performance if s.in_candidate_profile]

    if missing_high_demand_skills:
        top_missing = missing_high_demand_skills[0]
        recommendations.append(
            AnalyticsRecommendation(
                id="rec-skill-gap",
                category="High-Impact Skill",
                title=f"Highlight or upskill in {top_missing.skill}",
                rationale=(
                    f"{top_missing.skill} appears in {top_missing.demand_count} relevant "
                    "job postings but is not yet listed in your technical skills."
                ),
                priority="high",
                action_label="Update Candidate Profile",
                action_href="/profile",
            )
        )
    elif top_profile_skills:
        top_skill = top_profile_skills[0]
        recommendations.append(
            AnalyticsRecommendation(
                id="rec-top-skill",
                category="High-Performing Skill",
                title=f"Lead resumes with {top_skill.skill}",
                rationale=(
                    f"{top_skill.skill} appears in {top_skill.demand_count} tracked roles with a "
                    f"{top_skill.interview_rate}% interview correlation."
                ),
                priority="medium",
                action_label="Tailor Resume",
                action_href="/resumes",
            )
        )

    active_sources = [
        s for s in source_efficacy if s.applied_count > 0 or s.total_jobs_available > 0
    ]
    if active_sources:
        best_source = max(
            active_sources,
            key=lambda s: (
                s.conversion_rate,
                s.interview_count,
                s.applications_count,
                s.total_jobs_available,
            ),
        )
        recommendations.append(
            AnalyticsRecommendation(
                id="rec-top-source",
                category="Source Efficacy",
                title=f"Prioritize {best_source.label} job leads",
                rationale=(
                    f"{best_source.label} shows {best_source.conversion_rate}% interview "
                    f"conversion and {best_source.total_jobs_available} active verified openings."
                ),
                priority="medium",
                action_label="Filter Jobs by Source",
                action_href="/jobs",
            )
        )

    if summary.email_sent_count == 0:
        recommendations.append(
            AnalyticsRecommendation(
                id="rec-outreach-start",
                category="Outreach Optimization",
                title="Pair applications with approval-gated recruiter outreach",
                rationale=(
                    "You have not sent recruiter outreach emails yet. Combining tailored "
                    "applications with verified recruiter outreach improves response rates."
                ),
                priority="high",
                action_label="Open Outreach Studio",
                action_href="/outreach",
            )
        )
    elif summary.recruiter_response_rate < 25.0:
        recommendations.append(
            AnalyticsRecommendation(
                id="rec-outreach-followup",
                category="Outreach Optimization",
                title="Trigger follow-up drafts for unanswered outreach",
                rationale=(
                    f"Current recruiter response rate is {summary.recruiter_response_rate}%. "
                    "Sending timely 5-day follow-ups and LinkedIn notes boosts reply rates."
                ),
                priority="medium",
                action_label="Review Outreach Drafts",
                action_href="/outreach",
            )
        )

    return recommendations


def build_analytics_dashboard(
    db: Session,
    user_id: uuid.UUID,
    days: int | None = None,
    source_provider: str | None = None,
) -> AnalyticsDashboardResponse:
    """Compute pipeline conversion, recruiter outreach, source efficacy, and AI recommendations."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days) if days else None

    profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).first()
    candidate_skills = {
        s.strip().lower(): s.strip()
        for s in (profile.technical_skills if profile else [])
        if isinstance(s, str) and s.strip()
    }

    all_active_jobs = db.query(JobPosting).filter(JobPosting.is_active.is_(True)).all()
    jobs_by_id = {job.id: job for job in all_active_jobs}

    # Include inactive jobs referenced by user's applications so historical metrics remain accurate
    apps_query = db.query(JobApplication).filter(JobApplication.user_id == user_id)
    if cutoff is not None:
        apps_query = apps_query.filter(JobApplication.created_at >= cutoff)
    applications = apps_query.all()

    missing_job_ids = {
        app.job_posting_id for app in applications if app.job_posting_id not in jobs_by_id
    }
    if missing_job_ids:
        for job in db.query(JobPosting).filter(JobPosting.id.in_(list(missing_job_ids))).all():
            jobs_by_id[job.id] = job

    if source_provider:
        applications = [
            app
            for app in applications
            if (job := jobs_by_id.get(app.job_posting_id)) is not None
            and job.source_provider == source_provider
        ]

    reached_map = _reached_statuses_by_application(db, user_id, applications)

    emails_query = db.query(OutreachEmailDraft).filter(OutreachEmailDraft.user_id == user_id)
    linkedin_query = db.query(LinkedInOutreachDraft).filter(
        LinkedInOutreachDraft.user_id == user_id
    )
    if cutoff is not None:
        emails_query = emails_query.filter(OutreachEmailDraft.created_at >= cutoff)
        linkedin_query = linkedin_query.filter(LinkedInOutreachDraft.created_at >= cutoff)

    emails = emails_query.all()
    linkedin_drafts = linkedin_query.all()

    if source_provider:
        emails = [
            e
            for e in emails
            if e.job_posting_id
            and (j := jobs_by_id.get(e.job_posting_id))
            and j.source_provider == source_provider
        ]
        linkedin_drafts = [
            d
            for d in linkedin_drafts
            if d.job_posting_id
            and (j := jobs_by_id.get(d.job_posting_id))
            and j.source_provider == source_provider
        ]

    ready_count = 0
    applied_count = 0
    response_count = 0
    interview_count = 0
    offer_count = 0
    status_counter: Counter[str] = Counter()

    source_stats: dict[str, dict[str, int]] = defaultdict(
        lambda: {"applications": 0, "applied": 0, "interview": 0, "offer": 0}
    )
    role_stats: dict[str, dict[str, int]] = defaultdict(
        lambda: {"applications": 0, "applied": 0, "interview": 0, "response": 0}
    )
    skill_demand: Counter[str] = Counter()
    skill_interviews: Counter[str] = Counter()
    skill_display_names: dict[str, str] = dict(candidate_skills)

    for app in applications:
        status_counter[app.status] += 1
        reached = reached_map.get(app.id, {app.status})

        is_ready = bool(reached & READY_OR_BEYOND_STATUSES)
        is_applied = bool(reached & APPLIED_OR_BEYOND_STATUSES)
        is_response = bool(reached & RESPONSE_OR_BEYOND_STATUSES)
        is_interview = bool(reached & INTERVIEW_OR_BEYOND_STATUSES)
        is_offer = ApplicationStatus.OFFER_RECEIVED.value in reached

        if is_ready:
            ready_count += 1
        if is_applied:
            applied_count += 1
        if is_response:
            response_count += 1
        if is_interview:
            interview_count += 1
        if is_offer:
            offer_count += 1

        job = jobs_by_id.get(app.job_posting_id)
        if job:
            s_bucket = source_stats[job.source_provider]
            s_bucket["applications"] += 1
            if is_applied:
                s_bucket["applied"] += 1
            if is_interview:
                s_bucket["interview"] += 1
            if is_offer:
                s_bucket["offer"] += 1

            r_bucket = role_stats[job.job_title]
            r_bucket["applications"] += 1
            if is_applied:
                r_bucket["applied"] += 1
            if is_interview:
                r_bucket["interview"] += 1
            if is_response:
                r_bucket["response"] += 1

            for req in job.requirements or []:
                if isinstance(req, str) and req.strip():
                    key = req.strip().lower()
                    skill_display_names.setdefault(key, req.strip())
                    skill_demand[key] += 1
                    if is_interview:
                        skill_interviews[key] += 1

    outreach_metrics = _build_outreach_metrics(
        emails=emails,
        linkedin_drafts=linkedin_drafts,
        applied_count=applied_count,
        crm_response_count=response_count,
    )

    total_outreach_sent = outreach_metrics.email_sent + outreach_metrics.linkedin_copied
    summary = AnalyticsSummary(
        total_applications=len(applications),
        applied_count=applied_count,
        interview_count=interview_count,
        offer_count=offer_count,
        applied_to_interview_rate=_pct(interview_count, applied_count),
        interview_to_offer_rate=_pct(offer_count, interview_count),
        total_outreach_sent=total_outreach_sent,
        email_sent_count=outreach_metrics.email_sent,
        email_reply_count=outreach_metrics.email_replied,
        recruiter_response_rate=outreach_metrics.response_rate,
    )

    pipeline_funnel = _build_pipeline_funnel(
        total_apps=len(applications),
        ready_count=ready_count,
        applied_count=applied_count,
        response_count=response_count,
        interview_count=interview_count,
        offer_count=offer_count,
    )

    status_breakdown = [
        StatusBreakdownItem(status=status_name, count=status_counter[status_name])
        for status_name in APPLICATION_STATUS_ORDER
        if status_counter[status_name] > 0
    ]

    available_jobs_by_source: Counter[str] = Counter(j.source_provider for j in all_active_jobs)
    all_providers = sorted(
        set(available_jobs_by_source.keys()) | set(source_stats.keys()) | set(SOURCE_LABELS.keys())
    )
    source_efficacy = [
        SourceEfficacyItem(
            source_provider=provider,
            label=_format_source_label(provider),
            total_jobs_available=available_jobs_by_source.get(provider, 0),
            applications_count=source_stats[provider]["applications"],
            applied_count=source_stats[provider]["applied"],
            interview_count=source_stats[provider]["interview"],
            offer_count=source_stats[provider]["offer"],
            conversion_rate=_pct(
                source_stats[provider]["interview"], source_stats[provider]["applied"]
            ),
        )
        for provider in all_providers
        if not source_provider or provider == source_provider
    ]

    role_performance = [
        RolePerformanceItem(
            role=role,
            applications_count=counts["applications"],
            applied_count=counts["applied"],
            interview_count=counts["interview"],
            response_count=counts["response"],
            conversion_rate=_pct(counts["interview"], counts["applied"]),
        )
        for role, counts in sorted(
            role_stats.items(),
            key=lambda item: (item[1]["interview"], item[1]["applications"]),
            reverse=True,
        )[:8]
    ]

    # If user has no tracked applications yet, surface skill demand from active jobs
    if not skill_demand:
        for job in all_active_jobs:
            if source_provider and job.source_provider != source_provider:
                continue
            for req in job.requirements or []:
                if isinstance(req, str) and req.strip():
                    key = req.strip().lower()
                    skill_display_names.setdefault(key, req.strip())
                    skill_demand[key] += 1

    skill_performance = [
        SkillPerformanceItem(
            skill=skill_display_names.get(key, key.title()),
            demand_count=count,
            interview_jobs_count=skill_interviews.get(key, 0),
            interview_rate=_pct(skill_interviews.get(key, 0), count),
            in_candidate_profile=key in candidate_skills,
        )
        for key, count in skill_demand.most_common(10)
    ]

    recommendations = _build_recommendations(
        profile=profile,
        summary=summary,
        source_efficacy=source_efficacy,
        role_performance=role_performance,
        skill_performance=skill_performance,
    )

    return AnalyticsDashboardResponse(
        summary=summary,
        pipeline_funnel=pipeline_funnel,
        status_breakdown=status_breakdown,
        outreach_metrics=outreach_metrics,
        source_efficacy=source_efficacy,
        role_performance=role_performance,
        skill_performance=skill_performance,
        recommendations=recommendations,
        available_sources=sorted(set(available_jobs_by_source.keys()) | set(SOURCE_LABELS.keys())),
    )
