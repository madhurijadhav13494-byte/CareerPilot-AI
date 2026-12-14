"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Navbar } from "@/components/Navbar";
import {
  AnalyticsDashboardResponse,
  apiFetch,
  clearAuthSession,
  getAccessToken,
  UserInfo,
} from "@/lib/api";

const CHART_COLORS = ["#4f46e5", "#10b981", "#f59e0b", "#0ea5e9", "#ec4899", "#8b5cf6"];

const PRIORITY_BADGE: Record<string, string> = {
  high: "bg-rose-50 text-rose-700 border-rose-200",
  medium: "bg-amber-50 text-amber-700 border-amber-200",
  low: "bg-slate-100 text-slate-700 border-slate-200",
};

export default function AnalyticsPage() {
  const router = useRouter();
  const [user, setUser] = useState<UserInfo | null>(null);
  const [data, setData] = useState<AnalyticsDashboardResponse | null>(null);
  const [daysFilter, setDaysFilter] = useState<string>("all");
  const [sourceFilter, setSourceFilter] = useState<string>("all");
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadDashboard = useCallback(
    async (days: string, source: string, isInitial: boolean) => {
      if (isInitial) {
        setLoading(true);
      } else {
        setRefreshing(true);
      }
      setError(null);

      const params = new URLSearchParams();
      if (days !== "all") params.set("days", days);
      if (source !== "all") params.set("source_provider", source);
      const query = params.toString() ? `?${params.toString()}` : "";

      try {
        if (isInitial) {
          const [me, analytics] = await Promise.all([
            apiFetch<UserInfo>("/api/v1/auth/me"),
            apiFetch<AnalyticsDashboardResponse>(`/api/v1/analytics/dashboard${query}`),
          ]);
          setUser(me);
          setData(analytics);
        } else {
          const analytics = await apiFetch<AnalyticsDashboardResponse>(
            `/api/v1/analytics/dashboard${query}`
          );
          setData(analytics);
        }
      } catch (err) {
        if (isInitial) {
          clearAuthSession();
          router.replace("/login");
          return;
        }
        setError(err instanceof Error ? err.message : "Failed to load analytics");
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [router]
  );

  useEffect(() => {
    if (!getAccessToken()) {
      router.replace("/login");
      return;
    }
    loadDashboard("all", "all", true);
  }, [loadDashboard, router]);

  function handleDaysChange(nextDays: string) {
    setDaysFilter(nextDays);
    loadDashboard(nextDays, sourceFilter, false);
  }

  function handleSourceChange(nextSource: string) {
    setSourceFilter(nextSource);
    loadDashboard(daysFilter, nextSource, false);
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-600">
        Loading Career Analytics Dashboard...
      </div>
    );
  }

  const summary = data?.summary;

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar user={user} />
      <main className="mx-auto max-w-6xl px-4 py-8">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">
              Career Search Pipeline &amp; Outreach Analytics
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Monitor conversion rates, recruiter response metrics, job source efficacy, and
              AI-driven strategy recommendations.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <label className="text-xs font-medium text-slate-600">
              Timeframe
              <select
                aria-label="Timeframe filter"
                value={daysFilter}
                onChange={(e) => handleDaysChange(e.target.value)}
                className="ml-2 rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-sm text-slate-800"
              >
                <option value="all">All time</option>
                <option value="7">Last 7 days</option>
                <option value="30">Last 30 days</option>
                <option value="90">Last 90 days</option>
              </select>
            </label>

            <label className="text-xs font-medium text-slate-600">
              Job Source
              <select
                aria-label="Job source filter"
                value={sourceFilter}
                onChange={(e) => handleSourceChange(e.target.value)}
                className="ml-2 rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-sm text-slate-800"
              >
                <option value="all">All sources</option>
                {(data?.available_sources || []).map((src) => (
                  <option key={src} value={src}>
                    {src.replace("_", " ")}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </div>

        {error && (
          <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {error}
          </div>
        )}

        {refreshing && (
          <div className="mt-3 text-xs font-medium text-indigo-600">Refreshing analytics...</div>
        )}

        {summary && data && (
          <>
            {/* KPI Summary Cards */}
            <section className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div
                data-testid="kpi-applied-interview"
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Applied-to-Interview Rate
                </p>
                <p className="mt-2 text-3xl font-bold text-indigo-600">
                  {summary.applied_to_interview_rate}%
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  {summary.interview_count} interviews from {summary.applied_count} applied
                </p>
              </div>

              <div
                data-testid="kpi-recruiter-response"
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Recruiter Response Rate
                </p>
                <p className="mt-2 text-3xl font-bold text-emerald-600">
                  {summary.recruiter_response_rate}%
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  {summary.email_reply_count} email replies / {summary.email_sent_count} sent
                </p>
              </div>

              <div
                data-testid="kpi-total-applications"
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Tracked Applications
                </p>
                <p className="mt-2 text-3xl font-bold text-slate-900">
                  {summary.total_applications}
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  {summary.offer_count} offers · {summary.interview_to_offer_rate}% interview-to-offer
                </p>
              </div>

              <div
                data-testid="kpi-total-outreach"
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Outreach Activity
                </p>
                <p className="mt-2 text-3xl font-bold text-slate-900">
                  {summary.total_outreach_sent}
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  {data.outreach_metrics.email_sent} emails · {data.outreach_metrics.linkedin_copied}{" "}
                  LinkedIn notes
                </p>
              </div>
            </section>

            {/* Charts Row 1: Pipeline Funnel & Outreach Response */}
            <section className="mt-6 grid gap-6 lg:grid-cols-2">
              <div
                data-testid="chart-pipeline-funnel"
                className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
              >
                <h2 className="text-base font-semibold text-slate-900">
                  Pipeline Conversion Funnel
                </h2>
                <p className="mt-0.5 text-xs text-slate-500">
                  Application progression from tracked opportunities to interviews and offers.
                </p>
                <div className="mt-4 h-72 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.pipeline_funnel} margin={{ top: 10, right: 16, left: 0, bottom: 8 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="stage" tick={{ fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend />
                      <Bar dataKey="count" name="Applications" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                      <Bar
                        dataKey="conversion_rate"
                        name="Conversion (%)"
                        fill="#10b981"
                        radius={[4, 4, 0, 0]}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div
                data-testid="chart-outreach-metrics"
                className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
              >
                <h2 className="text-base font-semibold text-slate-900">
                  Recruiter Outreach &amp; Response Rates
                </h2>
                <p className="mt-0.5 text-xs text-slate-500">
                  Sent volume and response performance across Gmail, LinkedIn, and direct applications.
                </p>
                <div className="mt-4 h-72 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={data.outreach_metrics.channel_breakdown}
                      margin={{ top: 10, right: 16, left: 0, bottom: 8 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="channel" tick={{ fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend />
                      <Bar dataKey="sent" name="Sent / Applied" fill="#0ea5e9" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="responses" name="Responses" fill="#10b981" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </section>

            {/* Charts Row 2: Source Efficacy & Skill/Role Performance */}
            <section className="mt-6 grid gap-6 lg:grid-cols-2">
              <div
                data-testid="chart-source-efficacy"
                className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
              >
                <h2 className="text-base font-semibold text-slate-900">Job Source Efficacy</h2>
                <p className="mt-0.5 text-xs text-slate-500">
                  Applications, interviews, and conversion rates by job ingestion source.
                </p>
                <div className="mt-4 h-72 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.source_efficacy} margin={{ top: 10, right: 16, left: 0, bottom: 8 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend />
                      <Bar
                        dataKey="applications_count"
                        name="Applications"
                        fill="#4f46e5"
                        radius={[4, 4, 0, 0]}
                      />
                      <Bar
                        dataKey="interview_count"
                        name="Interviews"
                        fill="#f59e0b"
                        radius={[4, 4, 0, 0]}
                      />
                      <Bar
                        dataKey="conversion_rate"
                        name="Interview Rate (%)"
                        fill="#10b981"
                        radius={[4, 4, 0, 0]}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div
                data-testid="chart-skill-demand"
                className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
              >
                <h2 className="text-base font-semibold text-slate-900">
                  High-Performing Skills &amp; Demand
                </h2>
                <p className="mt-0.5 text-xs text-slate-500">
                  Top skills across tracked roles and their interview correlation.
                </p>
                <div className="mt-4 h-72 w-full">
                  {data.skill_performance.length > 0 ? (
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart
                        data={data.skill_performance.slice(0, 6)}
                        margin={{ top: 10, right: 16, left: 0, bottom: 8 }}
                      >
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="skill" tick={{ fontSize: 11 }} />
                        <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                        <Tooltip />
                        <Legend />
                        <Bar
                          dataKey="demand_count"
                          name="Role Demand"
                          fill="#8b5cf6"
                          radius={[4, 4, 0, 0]}
                        />
                        <Bar
                          dataKey="interview_jobs_count"
                          name="Interviews"
                          fill="#10b981"
                          radius={[4, 4, 0, 0]}
                        />
                      </BarChart>
                    </ResponsiveContainer>
                  ) : (
                    <div className="flex h-full items-center justify-center text-sm text-slate-500">
                      Track applications to unlock skill correlation metrics.
                    </div>
                  )}
                </div>
              </div>
            </section>

            {/* Role Performance & Status Distribution */}
            <section className="mt-6 grid gap-6 lg:grid-cols-2">
              <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
                <h2 className="text-base font-semibold text-slate-900">
                  Role Conversion Breakdown
                </h2>
                <p className="mt-0.5 text-xs text-slate-500">
                  Applied-to-interview conversion across your target job titles.
                </p>
                {data.role_performance.length > 0 ? (
                  <div className="mt-4 overflow-x-auto">
                    <table className="min-w-full text-left text-sm">
                      <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                        <tr>
                          <th className="py-2 pr-4">Role</th>
                          <th className="py-2 pr-4">Tracked</th>
                          <th className="py-2 pr-4">Interviews</th>
                          <th className="py-2">Conv. Rate</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {data.role_performance.map((r) => (
                          <tr key={r.role}>
                            <td className="py-2 pr-4 font-medium text-slate-900">{r.role}</td>
                            <td className="py-2 pr-4 text-slate-600">{r.applications_count}</td>
                            <td className="py-2 pr-4 text-slate-600">{r.interview_count}</td>
                            <td className="py-2 font-semibold text-indigo-600">
                              {r.conversion_rate}%
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p className="mt-4 text-sm text-slate-500">
                    No applications tracked yet.{" "}
                    <Link href="/jobs" className="font-medium text-indigo-600 hover:underline">
                      Browse verified jobs
                    </Link>{" "}
                    to start building role metrics.
                  </p>
                )}
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
                <h2 className="text-base font-semibold text-slate-900">
                  CRM Status Distribution
                </h2>
                <p className="mt-0.5 text-xs text-slate-500">
                  Current distribution of applications across CRM stages.
                </p>
                <div className="mt-4 h-60 w-full">
                  {data.status_breakdown.length > 0 ? (
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie
                          data={data.status_breakdown}
                          dataKey="count"
                          nameKey="status"
                          cx="50%"
                          cy="50%"
                          outerRadius={80}
                          label
                        >
                          {data.status_breakdown.map((entry, idx) => (
                            <Cell
                              key={entry.status}
                              fill={CHART_COLORS[idx % CHART_COLORS.length]}
                            />
                          ))}
                        </Pie>
                        <Tooltip />
                        <Legend />
                      </PieChart>
                    </ResponsiveContainer>
                  ) : (
                    <div className="flex h-full items-center justify-center text-sm text-slate-500">
                      No active CRM statuses yet.
                    </div>
                  )}
                </div>
              </div>
            </section>

            {/* AI-Driven Recommendations */}
            <section
              data-testid="ai-recommendations"
              className="mt-6 rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
            >
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-base font-semibold text-slate-900">
                    AI-Driven Recommendations on High-Performing Roles &amp; Skills
                  </h2>
                  <p className="mt-0.5 text-xs text-slate-500">
                    Personalized strategy guidance derived from your pipeline, outreach, and market
                    skill demand.
                  </p>
                </div>
              </div>

              <div className="mt-4 grid gap-4 md:grid-cols-2">
                {data.recommendations.map((rec) => (
                  <div
                    key={rec.id}
                    className="flex flex-col justify-between rounded-lg border border-slate-200 bg-slate-50 p-4"
                  >
                    <div>
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold uppercase tracking-wide text-indigo-600">
                          {rec.category}
                        </span>
                        <span
                          className={`rounded-full border px-2 py-0.5 text-xs font-medium capitalize ${
                            PRIORITY_BADGE[rec.priority] || PRIORITY_BADGE.medium
                          }`}
                        >
                          {rec.priority} priority
                        </span>
                      </div>
                      <h3 className="mt-2 text-sm font-semibold text-slate-900">{rec.title}</h3>
                      <p className="mt-1 text-xs text-slate-600">{rec.rationale}</p>
                    </div>
                    <div className="mt-4">
                      <Link
                        href={rec.action_href}
                        className="inline-flex items-center rounded-md bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700"
                      >
                        {rec.action_label} &rarr;
                      </Link>
                    </div>
                  </div>
                ))}
              </div>
            </section>
          </>
        )}
      </main>
    </div>
  );
}
