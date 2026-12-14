from pydantic import BaseModel


class AnalyticsSummary(BaseModel):
    """High-level KPI summary for a candidate's job search pipeline and outreach."""

    total_applications: int
    applied_count: int
    interview_count: int
    offer_count: int
    applied_to_interview_rate: float
    interview_to_offer_rate: float
    total_outreach_sent: int
    email_sent_count: int
    email_reply_count: int
    recruiter_response_rate: float


class PipelineFunnelStage(BaseModel):
    """Single stage in the application conversion funnel."""

    stage: str
    count: int
    conversion_rate: float


class StatusBreakdownItem(BaseModel):
    """Count of applications currently in a given CRM status."""

    status: str
    count: int


class OutreachChannelMetric(BaseModel):
    """Outreach volume and response rate for a single outreach channel."""

    channel: str
    sent: int
    responses: int
    response_rate: float


class OutreachMetrics(BaseModel):
    """Aggregated recruiter outreach metrics across email and LinkedIn."""

    email_drafts_total: int
    email_sent: int
    email_replied: int
    email_failed: int
    follow_ups_sent: int
    linkedin_drafts_total: int
    linkedin_copied: int
    response_rate: float
    channel_breakdown: list[OutreachChannelMetric]


class SourceEfficacyItem(BaseModel):
    """Pipeline efficacy metrics grouped by job source provider."""

    source_provider: str
    label: str
    total_jobs_available: int
    applications_count: int
    applied_count: int
    interview_count: int
    offer_count: int
    conversion_rate: float


class RolePerformanceItem(BaseModel):
    """Application and interview performance grouped by role title."""

    role: str
    applications_count: int
    applied_count: int
    interview_count: int
    response_count: int
    conversion_rate: float


class SkillPerformanceItem(BaseModel):
    """Skill demand and interview conversion correlation."""

    skill: str
    demand_count: int
    interview_jobs_count: int
    interview_rate: float
    in_candidate_profile: bool


class AnalyticsRecommendation(BaseModel):
    """Actionable AI-driven recommendation for optimizing job search strategy."""

    id: str
    category: str
    title: str
    rationale: str
    priority: str
    action_label: str
    action_href: str


class AnalyticsDashboardResponse(BaseModel):
    """Complete analytics payload for the Career Search Pipeline and Outreach Dashboard."""

    summary: AnalyticsSummary
    pipeline_funnel: list[PipelineFunnelStage]
    status_breakdown: list[StatusBreakdownItem]
    outreach_metrics: OutreachMetrics
    source_efficacy: list[SourceEfficacyItem]
    role_performance: list[RolePerformanceItem]
    skill_performance: list[SkillPerformanceItem]
    recommendations: list[AnalyticsRecommendation]
    available_sources: list[str]
