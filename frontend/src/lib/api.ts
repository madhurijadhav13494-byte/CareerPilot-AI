export interface UserInfo {
  id: string;
  email: string;
  full_name: string | null;
  role: "candidate" | "platform_admin" | "organization_coach";
  account_status: string;
  is_email_verified: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: UserInfo;
}

export interface EmploymentItem {
  company: string;
  title: string;
  location?: string | null;
  start_date: string;
  end_date?: string | null;
  is_current: boolean;
  description?: string | null;
}

export interface EducationItem {
  institution: string;
  degree: string;
  field_of_study?: string | null;
  start_year?: number | null;
  end_year?: number | null;
  grade?: string | null;
}

export interface CertificationItem {
  name: string;
  issuer?: string | null;
  issued_date?: string | null;
  credential_url?: string | null;
}

export interface ProjectItem {
  name: string;
  description?: string | null;
  url?: string | null;
  technologies: string[];
}

export interface CandidateProfile {
  id: string;
  user_id: string;
  full_name: string | null;
  phone: string | null;
  location: string | null;
  linkedin_url: string | null;
  portfolio_url: string | null;
  avatar_url: string | null;
  experience_level: string | null;
  current_job_title: string | null;
  summary: string | null;
  target_roles: string[];
  employment_history: EmploymentItem[];
  education: EducationItem[];
  technical_skills: string[];
  soft_skills: string[];
  certifications: CertificationItem[];
  projects: ProjectItem[];
  expected_salary_min: number | null;
  expected_salary_max: number | null;
  salary_currency: string;
  notice_period_days: number | null;
  workplace_preference: "remote" | "hybrid" | "onsite";
  created_at: string;
  updated_at: string;
}

export interface JobPosting {
  id: string;
  external_id: string;
  source_provider: string;
  dedup_key: string;
  job_title: string;
  company: string;
  location: string;
  workplace_type: "remote" | "hybrid" | "onsite" | string;
  experience_level: "entry" | "mid" | "senior" | "lead" | string;
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string;
  description: string;
  requirements: string[];
  posting_date: string;
  expires_at: string | null;
  original_application_url: string;
  is_active: boolean;
  last_seen_at: string;
  created_at: string;
  updated_at: string;
}

export interface JobSearchResponse {
  items: JobPosting[];
  total: number;
  limit: number;
  offset: number;
}

export interface CompatibilityFactorBreakdown {
  factor:
    | "technical_skills"
    | "professional_experience"
    | "education_requirements"
    | "location_preferences";
  label: string;
  weight: number;
  score: number;
  weighted_score: number;
  status: "matched" | "partial" | "gap" | "not_provided";
  explanation: string;
}

export interface SkillMatchDetail {
  skill: string;
  status: "matched" | "partial" | "unmentioned";
  evidence: string | null;
}

export interface JobCompatibility {
  job_id: string;
  job_title: string;
  company: string;
  overall_score: number;
  match_tier: "strong" | "good" | "moderate" | "low";
  summary: string;
  factors: CompatibilityFactorBreakdown[];
  matched_skills: string[];
  partially_matched_skills: string[];
  unmentioned_competencies: string[];
  skill_details: SkillMatchDetail[];
  unpopulated_profile_fields: string[];
  evaluated_at: string;
}

export interface JobMatchItem {
  job: JobPosting;
  compatibility: JobCompatibility;
}

export interface JobMatchListResponse {
  items: JobMatchItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface ResumeTemplateInfo {
  id: string;
  name: string;
  description: string;
  section_order: string[];
  accent: string;
}

export interface ValidationReport {
  passed: boolean;
  checked_items: number;
  rejected_claims: Array<{ category: string; claim: string; reason: string }>;
  warnings: string[];
  verified_entities: Record<string, number>;
}

export interface DiffToken {
  type: "equal" | "insert" | "delete";
  text: string;
}

export interface SectionMovement {
  section: string;
  baseline_index: number;
  tailored_index: number;
  moved: boolean;
}

export interface ResumeDiffSummary {
  summary_diff: {
    baseline_summary: string;
    tailored_summary: string;
    changed: boolean;
    tokens: DiffToken[];
  };
  section_order_changes: {
    baseline_order: string[];
    tailored_order: string[];
    reordered: boolean;
    movements: SectionMovement[];
  };
  emphasized_keywords: string[];
  skills_diff: {
    baseline_technical_skills: string[];
    tailored_technical_skills: string[];
    promoted_skills: string[];
    baseline_soft_skills: string[];
    tailored_soft_skills: string[];
  };
  experience_diffs: Array<{
    company: string;
    title: string;
    matched_keywords: string[];
    baseline_description: string;
    tailored_description: string;
    changed: boolean;
  }>;
}

export interface TailoredResume {
  id: string;
  user_id: string;
  job_posting_id: string;
  template_id: string;
  status: string;
  baseline_snapshot: Record<string, unknown>;
  tailored_content: {
    full_name?: string;
    summary?: string;
    section_order?: string[];
    emphasized_keywords?: string[];
    technical_skills?: string[];
    soft_skills?: string[];
    employment_history?: EmploymentItem[];
    projects?: ProjectItem[];
    education?: EducationItem[];
    certifications?: CertificationItem[];
  };
  validation_report: ValidationReport;
  diff_summary: ResumeDiffSummary;
  pdf_storage_key: string | null;
  docx_storage_key: string | null;
  pdf_size_bytes: number | null;
  docx_size_bytes: number | null;
  created_at: string;
  updated_at: string;
}

export interface JobIngestionRun {
  id: string;
  provider_name: string;
  status: string;
  fetched_count: number;
  created_count: number;
  deduplicated_count: number;
  expired_count: number;
  error_message: string | null;
  started_at: string;
  completed_at: string | null;
}

export interface JobIngestSummary {
  runs: JobIngestionRun[];
  total_fetched: number;
  total_created: number;
  total_deduplicated: number;
  total_expired: number;
}

const ACCESS_TOKEN_KEY = "cp_access_token";
const REFRESH_TOKEN_KEY = "cp_refresh_token";
const USER_KEY = "cp_user";

export function saveAuthSession(data: TokenResponse) {
  if (typeof window === "undefined") return;
  localStorage.setItem(ACCESS_TOKEN_KEY, data.access_token);
  localStorage.setItem(REFRESH_TOKEN_KEY, data.refresh_token);
  localStorage.setItem(USER_KEY, JSON.stringify(data.user));
}

export function clearAuthSession() {
  if (typeof window === "undefined") return;
  localStorage.removeItem(ACCESS_TOKEN_KEY);
  localStorage.removeItem(REFRESH_TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

export function getAccessToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(ACCESS_TOKEN_KEY);
}

export function getRefreshToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(REFRESH_TOKEN_KEY);
}

export function getStoredUser(): UserInfo | null {
  if (typeof window === "undefined") return null;
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as UserInfo;
  } catch {
    return null;
  }
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

const AUTH_NO_REFRESH_PATHS = new Set([
  "/api/v1/auth/login",
  "/api/v1/auth/register",
  "/api/v1/auth/refresh",
  "/api/v1/auth/google/callback",
  "/api/v1/auth/google/authorize",
]);

let refreshInFlight: Promise<string | null> | null = null;

function decodeBase64Url(segment: string): string {
  const normalized = segment.replace(/-/g, "+").replace(/_/g, "/");
  const padded = normalized.padEnd(normalized.length + ((4 - (normalized.length % 4)) % 4), "=");
  if (typeof atob === "function") {
    return atob(padded);
  }
  return Buffer.from(padded, "base64").toString("utf8");
}

function isTokenExpiringSoon(token: string, skewSeconds = 30): boolean {
  const parts = token.split(".");
  if (parts.length !== 3) {
    return false;
  }
  try {
    const payload = JSON.parse(decodeBase64Url(parts[1])) as { exp?: unknown };
    if (typeof payload.exp !== "number") {
      return false;
    }
    return payload.exp * 1000 <= Date.now() + skewSeconds * 1000;
  } catch {
    return false;
  }
}

function shouldAttemptRefresh(path: string): boolean {
  const cleanPath = path.split("?")[0];
  return !AUTH_NO_REFRESH_PATHS.has(cleanPath);
}

export async function refreshAuthSession(): Promise<string | null> {
  if (refreshInFlight) {
    return refreshInFlight;
  }

  const refreshToken = getRefreshToken();
  if (!refreshToken) {
    clearAuthSession();
    return null;
  }

  refreshInFlight = (async () => {
    try {
      const res = await fetch("/api/v1/auth/refresh", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
      if (!res.ok) {
        clearAuthSession();
        return null;
      }
      const data = (await res.json()) as TokenResponse;
      if (!data?.access_token || !data?.refresh_token) {
        clearAuthSession();
        return null;
      }
      saveAuthSession(data);
      return data.access_token;
    } catch {
      return null;
    }
  })().finally(() => {
    refreshInFlight = null;
  });

  return refreshInFlight;
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const canRefresh = shouldAttemptRefresh(path);
  let token = getAccessToken();
  if (canRefresh && token && isTokenExpiringSoon(token) && getRefreshToken()) {
    const refreshed = await refreshAuthSession();
    if (refreshed) {
      token = refreshed;
    }
  }

  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  let res = await fetch(path, { ...options, headers });

  if (res.status === 401 && canRefresh && getRefreshToken()) {
    const refreshed = await refreshAuthSession();
    if (refreshed) {
      const retryHeaders = new Headers(options.headers);
      if (!retryHeaders.has("Content-Type") && options.body) {
        retryHeaders.set("Content-Type", "application/json");
      }
      retryHeaders.set("Authorization", `Bearer ${refreshed}`);
      res = await fetch(path, { ...options, headers: retryHeaders });
    }
  }

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") {
        detail = body.detail;
      } else if (Array.isArray(body.detail)) {
        detail = body.detail.map((d: { msg?: string }) => d.msg || "Validation error").join(", ");
      }
    } catch {
      // ignore json parse errors
    }
    throw new ApiError(detail, res.status);
  }
  return (await res.json()) as T;
}

export async function apiDownloadBlob(path: string, filename: string): Promise<void> {
  const token = getAccessToken();
  const headers = new Headers();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  const res = await fetch(path, { headers });
  if (!res.ok) {
    throw new ApiError(`Download failed (${res.status})`, res.status);
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export interface RecruiterContact {
  id: string;
  company: string;
  job_posting_id: string | null;
  full_name: string;
  designation: string;
  department: string;
  public_email: string | null;
  profile_url: string;
  source_directory: string;
  is_verified: boolean;
  verified_at: string;
  created_at: string;
}

export interface GmailStatus {
  connected: boolean;
  email: string | null;
  scopes: string[];
  connected_at: string | null;
}

export interface GmailConnectUrlResponse {
  authorization_url: string;
  redirect_uri: string;
  scopes: string[];
  configured: boolean;
}

export interface OutreachEmailDraft {
  id: string;
  user_id: string;
  recruiter_id: string | null;
  job_posting_id: string | null;
  tailored_resume_id: string | null;
  recipient_email: string;
  recipient_name: string | null;
  subject: string;
  body_text: string;
  attachment_format: "pdf" | "docx";
  status: "draft" | "approved_sent" | "failed" | string;
  is_follow_up?: boolean;
  parent_draft_id?: string | null;
  gmail_message_id: string | null;
  gmail_thread_id?: string | null;
  approved_at: string | null;
  sent_at: string | null;
  reply_detected_at?: string | null;
  follow_up_generated_at?: string | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface LinkedInOutreachDraft {
  id: string;
  user_id: string;
  recruiter_id: string | null;
  job_posting_id: string | null;
  connection_note: string;
  follow_up_message: string;
  connection_note_length: number;
  follow_up_length: number;
  copied_count: number;
  created_at: string;
  updated_at: string;
}

export const APPLICATION_STATUSES = [
  "Saved",
  "Matched",
  "Resume Generated",
  "Ready to Apply",
  "Applied",
  "Recruiter Contacted",
  "Follow-up Required",
  "Response Received",
  "Interview Scheduled",
  "Interview Completed",
  "Rejected",
  "Offer Received",
  "Withdrawn",
] as const;

export type ApplicationStatus = (typeof APPLICATION_STATUSES)[number];

export interface ApplicationFormAnswerItem {
  key: string;
  question: string;
  answer: string;
  source: string;
  needs_review: boolean;
}

export interface ApplicationActivity {
  id: string;
  application_id: string;
  user_id: string;
  activity_type: string;
  from_status: string | null;
  to_status: string | null;
  summary: string;
  details: Record<string, unknown> | null;
  created_at: string;
}

export interface JobSummaryForApplication {
  id: string;
  job_title: string;
  company: string;
  location: string;
  workplace_type: string;
  experience_level: string;
  source_provider: string;
  original_application_url: string;
}

export interface JobApplication {
  id: string;
  user_id: string;
  job_posting_id: string;
  tailored_resume_id: string | null;
  status: ApplicationStatus | string;
  cover_letter_text: string | null;
  form_answers: ApplicationFormAnswerItem[];
  review_status: "not_prepared" | "pending_review" | "approved" | string;
  reviewed_at: string | null;
  applied_at: string | null;
  deadline_at?: string | null;
  interview_at?: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
  job: JobSummaryForApplication | null;
  activity_count: number;
}

export interface JobApplicationDetail extends JobApplication {
  activities: ApplicationActivity[];
}

export interface JobApplicationListResponse {
  items: JobApplication[];
  total: number;
  statuses: string[];
}

export interface NotificationItem {
  id: string;
  user_id: string;
  event_type:
    | "job_match"
    | "application_deadline"
    | "interview_reminder"
    | "follow_up_approval_required"
    | string;
  title: string;
  message: string;
  is_read: boolean;
  read_at: string | null;
  email_sent: boolean;
  email_sent_at: string | null;
  related_entity_type: string | null;
  related_entity_id: string | null;
  payload: Record<string, unknown> | null;
  created_at: string;
}

export interface NotificationListResponse {
  items: NotificationItem[];
  total: number;
  unread_count: number;
}

export interface AutomationPreferences {
  user_id: string;
  in_app_enabled: boolean;
  email_enabled: boolean;
  job_match_min_score: number;
  deadline_reminder_hours: number;
  interview_reminder_hours: number;
  follow_up_business_days: number;
  updated_at: string;
}

export interface AutomationEvaluateResponse {
  job_match_notifications: number;
  deadline_notifications: number;
  interview_notifications: number;
  follow_up_drafts_created: number;
  follow_up_notifications: number;
  total_notifications_created: number;
}

export type InterviewDomain =
  | "Python"
  | "Java"
  | "DSA"
  | "ML"
  | "System Design"
  | "Data Engineering"
  | "Behavioral";

export type InterviewMode = "text" | "voice";

export interface InterviewQuestion {
  id: string;
  order: number;
  prompt: string;
  topic: string;
  expected_concepts: string[];
  rubric_points: string[];
}

export interface InterviewResponseRecord {
  question_id: string;
  answer_text: string;
  input_mode: string;
  transcript_confidence: number | null;
  duration_seconds: number | null;
  submitted_at: string;
}

export interface QuestionEvaluation {
  question_id: string;
  score: number;
  strengths: string[];
  gaps: string[];
  suggestion: string;
}

export interface MockInterviewSession {
  id: string;
  user_id: string;
  job_posting_id: string | null;
  job_title: string | null;
  company: string | null;
  domain: InterviewDomain | string;
  input_mode: InterviewMode | string;
  status: "in_progress" | "completed" | string;
  difficulty: string;
  questions: InterviewQuestion[];
  responses: InterviewResponseRecord[];
  overall_score: number | null;
  feedback_summary: string | null;
  improvement_suggestions: string[] | null;
  question_evaluations: QuestionEvaluation[] | null;
  started_at: string;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface MockInterviewHistoryResponse {
  items: MockInterviewSession[];
  total: number;
  completed_count: number;
  average_score: number | null;
  domains: string[];
}

export interface AnalyticsSummary {
  total_applications: number;
  applied_count: number;
  interview_count: number;
  offer_count: number;
  applied_to_interview_rate: number;
  interview_to_offer_rate: number;
  total_outreach_sent: number;
  email_sent_count: number;
  email_reply_count: number;
  recruiter_response_rate: number;
}

export interface PipelineFunnelStage {
  stage: string;
  count: number;
  conversion_rate: number;
}

export interface StatusBreakdownItem {
  status: string;
  count: number;
}

export interface OutreachChannelMetric {
  channel: string;
  sent: number;
  responses: number;
  response_rate: number;
}

export interface OutreachMetrics {
  email_drafts_total: number;
  email_sent: number;
  email_replied: number;
  email_failed: number;
  follow_ups_sent: number;
  linkedin_drafts_total: number;
  linkedin_copied: number;
  response_rate: number;
  channel_breakdown: OutreachChannelMetric[];
}

export interface SourceEfficacyItem {
  source_provider: string;
  label: string;
  total_jobs_available: number;
  applications_count: number;
  applied_count: number;
  interview_count: number;
  offer_count: number;
  conversion_rate: number;
}

export interface RolePerformanceItem {
  role: string;
  applications_count: number;
  applied_count: number;
  interview_count: number;
  response_count: number;
  conversion_rate: number;
}

export interface SkillPerformanceItem {
  skill: string;
  demand_count: number;
  interview_jobs_count: number;
  interview_rate: number;
  in_candidate_profile: boolean;
}

export interface AnalyticsRecommendation {
  id: string;
  category: string;
  title: string;
  rationale: string;
  priority: string;
  action_label: string;
  action_href: string;
}

export interface AnalyticsDashboardResponse {
  summary: AnalyticsSummary;
  pipeline_funnel: PipelineFunnelStage[];
  status_breakdown: StatusBreakdownItem[];
  outreach_metrics: OutreachMetrics;
  source_efficacy: SourceEfficacyItem[];
  role_performance: RolePerformanceItem[];
  skill_performance: SkillPerformanceItem[];
  recommendations: AnalyticsRecommendation[];
  available_sources: string[];
}
