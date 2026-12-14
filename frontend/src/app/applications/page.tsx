"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Navbar } from "@/components/Navbar";
import {
  APPLICATION_STATUSES,
  ApplicationFormAnswerItem,
  apiFetch,
  clearAuthSession,
  getAccessToken,
  JobApplication,
  JobApplicationDetail,
  JobApplicationListResponse,
  JobPosting,
  JobSearchResponse,
  TailoredResume,
  UserInfo,
} from "@/lib/api";

const REVIEW_BADGE: Record<string, { label: string; cls: string }> = {
  not_prepared: { label: "Not Prepared", cls: "bg-slate-100 text-slate-700" },
  pending_review: { label: "Pending Candidate Review", cls: "bg-amber-100 text-amber-800" },
  approved: { label: "Reviewed & Approved", cls: "bg-emerald-100 text-emerald-800" },
};

export default function ApplicationsCrmPage() {
  const router = useRouter();
  const [user, setUser] = useState<UserInfo | null>(null);
  const [jobs, setJobs] = useState<JobPosting[]>([]);
  const [resumes, setResumes] = useState<TailoredResume[]>([]);
  const [applications, setApplications] = useState<JobApplication[]>([]);
  const [viewMode, setViewMode] = useState<"kanban" | "table">("kanban");
  const [searchQuery, setSearchQuery] = useState("");

  const [selectedJobId, setSelectedJobId] = useState("");
  const [selectedResumeId, setSelectedResumeId] = useState("");
  const [draggedAppId, setDraggedAppId] = useState<string | null>(null);
  const [dragOverStatus, setDragOverStatus] = useState<string | null>(null);

  // Assistant modal state
  const [assistantApp, setAssistantApp] = useState<JobApplication | null>(null);
  const [coverLetterDraft, setCoverLetterDraft] = useState("");
  const [formAnswersDraft, setFormAnswersDraft] = useState<ApplicationFormAnswerItem[]>([]);

  // Activity history modal state
  const [historyDetail, setHistoryDetail] = useState<JobApplicationDetail | null>(null);
  const [newNote, setNewNote] = useState("");

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!getAccessToken()) {
      router.replace("/login");
      return;
    }

    Promise.all([
      apiFetch<UserInfo>("/api/v1/auth/me"),
      apiFetch<JobSearchResponse>("/api/v1/jobs?limit=50"),
      apiFetch<TailoredResume[]>("/api/v1/resumes/tailored"),
      apiFetch<JobApplicationListResponse>("/api/v1/applications"),
    ])
      .then(([me, jobRes, resumeList, appList]) => {
        setUser(me);
        setJobs(jobRes.items);
        setResumes(resumeList);
        setApplications(appList.items);
        if (jobRes.items.length > 0) {
          setSelectedJobId(jobRes.items[0].id);
        }
        if (resumeList.length > 0) {
          setSelectedResumeId(resumeList[0].id);
        }
      })
      .catch(() => {
        clearAuthSession();
        router.replace("/login");
      })
      .finally(() => setLoading(false));
  }, [router]);

  const filteredApplications = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return applications;
    return applications.filter((app) => {
      const title = app.job?.job_title.toLowerCase() ?? "";
      const company = app.job?.company.toLowerCase() ?? "";
      const status = app.status.toLowerCase();
      return title.includes(q) || company.includes(q) || status.includes(q);
    });
  }, [applications, searchQuery]);

  async function refreshApplications() {
    const res = await apiFetch<JobApplicationListResponse>("/api/v1/applications");
    setApplications(res.items);
  }

  async function handleTrackJob() {
    if (!selectedJobId) return;
    setBusy(true);
    setError(null);
    setStatusMsg(null);
    try {
      const created = await apiFetch<JobApplication>("/api/v1/applications", {
        method: "POST",
        body: JSON.stringify({
          job_posting_id: selectedJobId,
          tailored_resume_id: selectedResumeId || null,
          status: "Saved",
        }),
      });
      await refreshApplications();
      setStatusMsg(
        `Tracked "${created.job?.job_title ?? "Job"}" at ${created.job?.company ?? "company"} in CRM.`
      );
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to track job application.");
    } finally {
      setBusy(false);
    }
  }

  async function handleStatusTransition(appId: string, nextStatus: string) {
    setError(null);
    setStatusMsg(null);
    setApplications((prev) =>
      prev.map((a) => (a.id === appId ? { ...a, status: nextStatus } : a))
    );
    try {
      const updated = await apiFetch<JobApplication>(`/api/v1/applications/${appId}/status`, {
        method: "PATCH",
        body: JSON.stringify({ status: nextStatus }),
      });
      setApplications((prev) => prev.map((a) => (a.id === appId ? updated : a)));
      setStatusMsg(`Updated status to "${updated.status}".`);
      if (historyDetail && historyDetail.id === appId) {
        const refreshedDetail = await apiFetch<JobApplicationDetail>(
          `/api/v1/applications/${appId}`
        );
        setHistoryDetail(refreshedDetail);
      }
    } catch (err: unknown) {
      await refreshApplications();
      setError(err instanceof Error ? err.message : "Failed to update status.");
    }
  }

  function openAssistant(app: JobApplication) {
    setAssistantApp(app);
    setCoverLetterDraft(app.cover_letter_text ?? "");
    setFormAnswersDraft(app.form_answers ?? []);
  }

  async function handlePrepareAssistant() {
    if (!assistantApp) return;
    setBusy(true);
    setError(null);
    try {
      const prepared = await apiFetch<JobApplication>(
        `/api/v1/applications/${assistantApp.id}/prepare`,
        {
          method: "POST",
          body: JSON.stringify({
            tailored_resume_id: assistantApp.tailored_resume_id || selectedResumeId || null,
          }),
        }
      );
      setAssistantApp(prepared);
      setCoverLetterDraft(prepared.cover_letter_text ?? "");
      setFormAnswersDraft(prepared.form_answers ?? []);
      setApplications((prev) => prev.map((a) => (a.id === prepared.id ? prepared : a)));
      setStatusMsg(
        "Generated tailored cover letter and pre-populated form answers from your verified profile."
      );
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to prepare application materials.");
    } finally {
      setBusy(false);
    }
  }

  async function handleSaveAssistant(approveReview: boolean) {
    if (!assistantApp) return;
    setBusy(true);
    setError(null);
    try {
      const saved = await apiFetch<JobApplication>(
        `/api/v1/applications/${assistantApp.id}/assistant`,
        {
          method: "PUT",
          body: JSON.stringify({
            cover_letter_text: coverLetterDraft,
            form_answers: formAnswersDraft,
            approve_review: approveReview,
          }),
        }
      );
      setAssistantApp(saved);
      setCoverLetterDraft(saved.cover_letter_text ?? "");
      setFormAnswersDraft(saved.form_answers ?? []);
      setApplications((prev) => prev.map((a) => (a.id === saved.id ? saved : a)));
      setStatusMsg(
        approveReview
          ? "Application materials explicitly reviewed and approved!"
          : "Saved draft edits (pending candidate review)."
      );
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to save application materials.");
    } finally {
      setBusy(false);
    }
  }

  async function openHistory(appId: string) {
    setBusy(true);
    setError(null);
    try {
      const detail = await apiFetch<JobApplicationDetail>(`/api/v1/applications/${appId}`);
      setHistoryDetail(detail);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load activity history.");
    } finally {
      setBusy(false);
    }
  }

  async function handleAddNote() {
    if (!historyDetail || !newNote.trim()) return;
    setBusy(true);
    setError(null);
    try {
      await apiFetch(`/api/v1/applications/${historyDetail.id}/activities`, {
        method: "POST",
        body: JSON.stringify({ summary: newNote.trim() }),
      });
      setNewNote("");
      const refreshed = await apiFetch<JobApplicationDetail>(
        `/api/v1/applications/${historyDetail.id}`
      );
      setHistoryDetail(refreshed);
      await refreshApplications();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to add activity note.");
    } finally {
      setBusy(false);
    }
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-50">
        <Navbar user={user} />
        <main className="mx-auto max-w-6xl px-4 py-10 text-sm text-slate-500">
          Loading Application CRM...
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar user={user} />
      <main className="mx-auto max-w-[1400px] px-4 py-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">
              Job Application CRM &amp; Application Assistant
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Prepare tailored cover letters and pre-populated application answers from verified
              data, review explicitly before external submission, and track every stage in Kanban or
              Tabular view.
            </p>
          </div>
          <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white p-1">
            <button
              type="button"
              onClick={() => setViewMode("kanban")}
              className={`rounded-md px-3 py-1.5 text-sm font-medium ${
                viewMode === "kanban"
                  ? "bg-indigo-600 text-white"
                  : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              Kanban View
            </button>
            <button
              type="button"
              onClick={() => setViewMode("table")}
              className={`rounded-md px-3 py-1.5 text-sm font-medium ${
                viewMode === "table"
                  ? "bg-indigo-600 text-white"
                  : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              Tabular View
            </button>
          </div>
        </div>

        {error && (
          <div className="mt-4 rounded-md border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
            {error}
          </div>
        )}
        {statusMsg && (
          <div className="mt-4 rounded-md border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-700">
            {statusMsg}
          </div>
        )}

        {/* Track new job bar */}
        <section className="mt-6 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="grid gap-3 md:grid-cols-12 md:items-end">
            <div className="md:col-span-4">
              <label className="block text-xs font-medium text-slate-700">
                Select Job Posting to Track
              </label>
              <select
                aria-label="Select Job Posting to Track"
                value={selectedJobId}
                onChange={(e) => setSelectedJobId(e.target.value)}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
              >
                {jobs.map((j) => (
                  <option key={j.id} value={j.id}>
                    {j.job_title} — {j.company} ({j.source_provider})
                  </option>
                ))}
              </select>
            </div>
            <div className="md:col-span-3">
              <label className="block text-xs font-medium text-slate-700">
                Tailored Resume (Optional)
              </label>
              <select
                aria-label="Tailored Resume"
                value={selectedResumeId}
                onChange={(e) => setSelectedResumeId(e.target.value)}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="">None linked</option>
                {resumes.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.template_id} ({new Date(r.created_at).toLocaleDateString()})
                  </option>
                ))}
              </select>
            </div>
            <div className="md:col-span-2">
              <button
                type="button"
                disabled={busy || !selectedJobId}
                onClick={handleTrackJob}
                className="w-full rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                Track Job in CRM
              </button>
            </div>
            <div className="md:col-span-3">
              <label className="block text-xs font-medium text-slate-700">Filter Applications</label>
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search role, company, or status..."
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>
        </section>

        {/* CRM View */}
        {viewMode === "kanban" ? (
          <section className="mt-6 overflow-x-auto pb-4">
            <div className="flex min-w-max gap-4">
              {APPLICATION_STATUSES.map((colStatus) => {
                const colItems = filteredApplications.filter((a) => a.status === colStatus);
                const isDropTarget = dragOverStatus === colStatus;
                return (
                  <div
                    key={colStatus}
                    data-testid={`kanban-column-${colStatus}`}
                    onDragOver={(e) => {
                      e.preventDefault();
                      setDragOverStatus(colStatus);
                    }}
                    onDragLeave={() => setDragOverStatus(null)}
                    onDrop={(e) => {
                      e.preventDefault();
                      setDragOverStatus(null);
                      const appId = e.dataTransfer.getData("text/plain") || draggedAppId;
                      if (appId) {
                        handleStatusTransition(appId, colStatus);
                      }
                      setDraggedAppId(null);
                    }}
                    className={`w-72 shrink-0 rounded-xl border p-3 transition-colors ${
                      isDropTarget
                        ? "border-indigo-500 bg-indigo-50/70"
                        : "border-slate-200 bg-slate-100/70"
                    }`}
                  >
                    <div className="mb-3 flex items-center justify-between">
                      <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-700">
                        {colStatus}
                      </h2>
                      <span className="rounded-full bg-white px-2 py-0.5 text-xs font-semibold text-slate-600 shadow-xs">
                        {colItems.length}
                      </span>
                    </div>

                    <div className="space-y-3">
                      {colItems.length === 0 ? (
                        <p className="rounded-lg border border-dashed border-slate-300 p-4 text-center text-xs text-slate-400">
                          Drop application here
                        </p>
                      ) : (
                        colItems.map((app) => {
                          const badge = REVIEW_BADGE[app.review_status] ?? REVIEW_BADGE.not_prepared;
                          return (
                            <div
                              key={app.id}
                              draggable
                              onDragStart={(e) => {
                                setDraggedAppId(app.id);
                                e.dataTransfer.setData("text/plain", app.id);
                              }}
                              className="cursor-grab rounded-lg border border-slate-200 bg-white p-3 shadow-xs active:cursor-grabbing"
                            >
                              <div className="flex items-start justify-between gap-2">
                                <div>
                                  <p className="text-sm font-semibold text-slate-900">
                                    {app.job?.job_title ?? "Job Posting"}
                                  </p>
                                  <p className="text-xs text-slate-600">
                                    {app.job?.company ?? "Company"} · {app.job?.location ?? ""}
                                  </p>
                                </div>
                              </div>

                              {app.job && (
                                <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
                                  <span className="rounded bg-slate-100 px-1.5 py-0.5 uppercase">
                                    {app.job.source_provider}
                                  </span>
                                  <a
                                    href={app.job.original_application_url}
                                    target="_blank"
                                    rel="noreferrer"
                                    className="text-indigo-600 hover:underline"
                                  >
                                    Source URL
                                  </a>
                                </div>
                              )}

                              <div className="mt-2">
                                <span
                                  className={`inline-block rounded-full px-2 py-0.5 text-[11px] font-medium ${badge.cls}`}
                                >
                                  {badge.label}
                                </span>
                              </div>

                              <div className="mt-2">
                                <select
                                  aria-label={`Status for ${app.job?.job_title ?? app.id}`}
                                  value={app.status}
                                  onChange={(e) => handleStatusTransition(app.id, e.target.value)}
                                  className="w-full rounded border border-slate-300 bg-white px-2 py-1 text-xs text-slate-700"
                                >
                                  {APPLICATION_STATUSES.map((s) => (
                                    <option key={s} value={s}>
                                      {s}
                                    </option>
                                  ))}
                                </select>
                              </div>

                              <div className="mt-3 flex gap-2">
                                <button
                                  type="button"
                                  onClick={() => openAssistant(app)}
                                  className="flex-1 rounded bg-indigo-50 px-2 py-1.5 text-xs font-medium text-indigo-700 hover:bg-indigo-100"
                                >
                                  Prepare / Review
                                </button>
                                <button
                                  type="button"
                                  onClick={() => openHistory(app.id)}
                                  className="rounded border border-slate-200 px-2 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                                >
                                  History ({app.activity_count})
                                </button>
                              </div>
                            </div>
                          );
                        })
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </section>
        ) : (
          <section className="mt-6 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
                <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-600">
                  <tr>
                    <th className="px-4 py-3">Role &amp; Company</th>
                    <th className="px-4 py-3">Source (FR-018)</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Assistant Review</th>
                    <th className="px-4 py-3">Updated</th>
                    <th className="px-4 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200">
                  {filteredApplications.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                        No tracked applications yet. Select a job posting above to track it in CRM.
                      </td>
                    </tr>
                  ) : (
                    filteredApplications.map((app) => {
                      const badge = REVIEW_BADGE[app.review_status] ?? REVIEW_BADGE.not_prepared;
                      return (
                        <tr key={app.id} className="hover:bg-slate-50">
                          <td className="px-4 py-3">
                            <p className="font-medium text-slate-900">
                              {app.job?.job_title ?? "Job Posting"}
                            </p>
                            <p className="text-xs text-slate-500">
                              {app.job?.company ?? ""} · {app.job?.location ?? ""}
                            </p>
                          </td>
                          <td className="px-4 py-3 text-xs">
                            {app.job ? (
                              <a
                                href={app.job.original_application_url}
                                target="_blank"
                                rel="noreferrer"
                                className="text-indigo-600 hover:underline"
                              >
                                {app.job.source_provider} ↗
                              </a>
                            ) : (
                              "—"
                            )}
                          </td>
                          <td className="px-4 py-3">
                            <select
                              aria-label={`Table status for ${app.job?.job_title ?? app.id}`}
                              value={app.status}
                              onChange={(e) => handleStatusTransition(app.id, e.target.value)}
                              className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
                            >
                              {APPLICATION_STATUSES.map((s) => (
                                <option key={s} value={s}>
                                  {s}
                                </option>
                              ))}
                            </select>
                          </td>
                          <td className="px-4 py-3">
                            <span
                              className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ${badge.cls}`}
                            >
                              {badge.label}
                            </span>
                          </td>
                          <td className="px-4 py-3 text-xs text-slate-500">
                            {new Date(app.updated_at).toLocaleString()}
                          </td>
                          <td className="px-4 py-3 text-right">
                            <div className="inline-flex gap-2">
                              <button
                                type="button"
                                onClick={() => openAssistant(app)}
                                className="rounded bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-100"
                              >
                                Prepare / Review
                              </button>
                              <button
                                type="button"
                                onClick={() => openHistory(app.id)}
                                className="rounded border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                              >
                                History ({app.activity_count})
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </section>
        )}

        {/* Application Assistant Modal */}
        {assistantApp && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
            <div className="max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-xl bg-white p-6 shadow-xl">
              <div className="flex items-start justify-between gap-4 border-b border-slate-200 pb-4">
                <div>
                  <h2 className="text-lg font-bold text-slate-900">
                    Application Assistant: {assistantApp.job?.job_title}
                  </h2>
                  <p className="text-sm text-slate-600">
                    {assistantApp.job?.company} · Source: {assistantApp.job?.source_provider}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setAssistantApp(null)}
                  className="rounded-md border border-slate-300 px-3 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  Close
                </button>
              </div>

              <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                <strong>Explicit Candidate Review Required:</strong> Generated cover letters and
                pre-populated form answers use only your verified profile data. Review and approve
                all fields prior to any external submission.
              </div>

              <div className="mt-4 flex flex-wrap items-center gap-3">
                <button
                  type="button"
                  disabled={busy}
                  onClick={handlePrepareAssistant}
                  className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
                >
                  Generate Cover Letter &amp; Form Answers
                </button>
                {assistantApp.job && assistantApp.review_status === "approved" && (
                  <a
                    href={assistantApp.job.original_application_url}
                    target="_blank"
                    rel="noreferrer"
                    className="rounded-md border border-emerald-600 px-4 py-2 text-sm font-medium text-emerald-700 hover:bg-emerald-50"
                  >
                    Open External Application ↗
                  </a>
                )}
              </div>

              <div className="mt-5">
                <label className="block text-sm font-semibold text-slate-800">
                  Tailored Cover Letter
                </label>
                <textarea
                  rows={8}
                  value={coverLetterDraft}
                  onChange={(e) => setCoverLetterDraft(e.target.value)}
                  placeholder="Click 'Generate Cover Letter & Form Answers' to draft from your verified profile..."
                  className="mt-1 w-full rounded-md border border-slate-300 p-3 text-sm text-slate-800"
                />
              </div>

              <div className="mt-5">
                <h3 className="text-sm font-semibold text-slate-800">
                  Pre-Populated Application Form Answers
                </h3>
                {formAnswersDraft.length === 0 ? (
                  <p className="mt-2 text-xs text-slate-500">
                    No form answers prepared yet. Click &quot;Generate Cover Letter &amp; Form
                    Answers&quot;.
                  </p>
                ) : (
                  <div className="mt-2 space-y-3">
                    {formAnswersDraft.map((item, idx) => (
                      <div
                        key={item.key}
                        className="rounded-lg border border-slate-200 bg-slate-50 p-3"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <label className="text-xs font-semibold text-slate-700">
                            {item.question}
                          </label>
                          <div className="flex items-center gap-2">
                            <span className="rounded bg-white px-2 py-0.5 text-[11px] text-slate-600 border border-slate-200">
                              {item.source === "verified_profile"
                                ? "Verified Profile"
                                : "Needs Candidate Input"}
                            </span>
                            {item.needs_review && (
                              <span className="rounded bg-amber-100 px-2 py-0.5 text-[11px] font-medium text-amber-800">
                                Needs Review
                              </span>
                            )}
                          </div>
                        </div>
                        <input
                          type="text"
                          value={item.answer}
                          onChange={(e) => {
                            const val = e.target.value;
                            setFormAnswersDraft((prev) =>
                              prev.map((row, i) =>
                                i === idx ? { ...row, answer: val, needs_review: false } : row
                              )
                            );
                          }}
                          className="mt-1.5 w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                        />
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="mt-6 flex flex-wrap justify-end gap-3 border-t border-slate-200 pt-4">
                <button
                  type="button"
                  disabled={busy || !coverLetterDraft.trim()}
                  onClick={() => handleSaveAssistant(false)}
                  className="rounded-md border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                >
                  Save Draft
                </button>
                <button
                  type="button"
                  disabled={busy || !coverLetterDraft.trim()}
                  onClick={() => handleSaveAssistant(true)}
                  className="rounded-md bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
                >
                  Approve Review &amp; Mark Ready
                </button>
              </div>
            </div>
          </div>
        )}

        {/* Activity History Modal */}
        {historyDetail && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
            <div className="max-h-[85vh] w-full max-w-2xl overflow-y-auto rounded-xl bg-white p-6 shadow-xl">
              <div className="flex items-start justify-between gap-4 border-b border-slate-200 pb-3">
                <div>
                  <h2 className="text-lg font-bold text-slate-900">
                    Activity History: {historyDetail.job?.job_title}
                  </h2>
                  <p className="text-xs text-slate-600">
                    {historyDetail.job?.company} · Current Status:{" "}
                    <strong>{historyDetail.status}</strong>
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setHistoryDetail(null)}
                  className="rounded-md border border-slate-300 px-3 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  Close
                </button>
              </div>

              <div className="mt-4 flex gap-2">
                <input
                  type="text"
                  value={newNote}
                  onChange={(e) => setNewNote(e.target.value)}
                  placeholder="Add a note (e.g., Recruiter call scheduled for Tuesday)..."
                  className="flex-1 rounded-md border border-slate-300 px-3 py-2 text-sm"
                />
                <button
                  type="button"
                  disabled={busy || !newNote.trim()}
                  onClick={handleAddNote}
                  className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
                >
                  Add Note
                </button>
              </div>

              <ul className="mt-5 space-y-3">
                {historyDetail.activities.map((act) => (
                  <li
                    key={act.id}
                    className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm"
                  >
                    <div className="flex items-center justify-between text-xs text-slate-500">
                      <span className="font-semibold uppercase text-indigo-700">
                        {act.activity_type.replace(/_/g, " ")}
                      </span>
                      <span>{new Date(act.created_at).toLocaleString()}</span>
                    </div>
                    <p className="mt-1 text-slate-800">{act.summary}</p>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
