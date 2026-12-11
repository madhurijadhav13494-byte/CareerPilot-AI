"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Navbar } from "@/components/Navbar";
import {
  apiDownloadBlob,
  apiFetch,
  clearAuthSession,
  getAccessToken,
  JobPosting,
  JobSearchResponse,
  ResumeTemplateInfo,
  TailoredResume,
  UserInfo,
} from "@/lib/api";

function ResumeStudioContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const initialJobId = searchParams.get("jobId") || "";

  const [user, setUser] = useState<UserInfo | null>(null);
  const [jobs, setJobs] = useState<JobPosting[]>([]);
  const [templates, setTemplates] = useState<ResumeTemplateInfo[]>([]);
  const [history, setHistory] = useState<TailoredResume[]>([]);
  const [selectedJobId, setSelectedJobId] = useState(initialJobId);
  const [selectedTemplateId, setSelectedTemplateId] = useState("classic_ats");
  const [activeResume, setActiveResume] = useState<TailoredResume | null>(null);

  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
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
      apiFetch<ResumeTemplateInfo[]>("/api/v1/resumes/templates"),
      apiFetch<TailoredResume[]>("/api/v1/resumes/tailored"),
    ])
      .then(([me, jobRes, tplRes, tailoredRes]) => {
        setUser(me);
        setJobs(jobRes.items);
        setTemplates(tplRes);
        setHistory(tailoredRes);
        if (!initialJobId && jobRes.items.length > 0) {
          setSelectedJobId(jobRes.items[0].id);
        }
        if (tailoredRes.length > 0) {
          setActiveResume(tailoredRes[0]);
        }
      })
      .catch(() => {
        clearAuthSession();
        router.replace("/login");
      })
      .finally(() => setLoading(false));
  }, [router, initialJobId]);

  async function handleGenerate() {
    if (!selectedJobId) {
      setError("Please select a target job posting.");
      return;
    }
    setGenerating(true);
    setError(null);
    setStatusMsg(null);
    try {
      const created = await apiFetch<TailoredResume>("/api/v1/resumes/tailor", {
        method: "POST",
        body: JSON.stringify({
          job_posting_id: selectedJobId,
          template_id: selectedTemplateId,
        }),
      });
      setActiveResume(created);
      setHistory((prev) => [created, ...prev]);
      setStatusMsg(
        "Tailored PDF and DOCX resumes generated, verified for factual consistency, and stored."
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate tailored resume");
    } finally {
      setGenerating(false);
    }
  }

  async function handleDownload(format: "pdf" | "docx") {
    if (!activeResume) return;
    setError(null);
    try {
      await apiDownloadBlob(
        `/api/v1/resumes/tailored/${activeResume.id}/download?format=${format}`,
        `tailored-resume-${activeResume.template_id}-${activeResume.id.slice(0, 8)}.${format}`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : `Failed to download ${format.toUpperCase()}`);
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-slate-600">
        Loading Resume Studio...
      </div>
    );
  }

  const jobMap = new Map(jobs.map((j) => [j.id, j]));
  const activeJob = activeResume ? jobMap.get(activeResume.job_posting_id) : undefined;

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar user={user} />
      <main className="mx-auto max-w-6xl px-4 py-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">AI Resume Studio & Comparison</h1>
            <p className="mt-1 text-sm text-slate-600">
              Generate ATS-optimized PDF and DOCX resumes tailored to a target role, with strict
              factual consistency verification and side-by-side diff inspection.
            </p>
          </div>
        </div>

        {error && (
          <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
            {error}
          </div>
        )}
        {statusMsg && (
          <div className="mt-4 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700">
            {statusMsg}
          </div>
        )}

        <section className="mt-6 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-lg font-semibold text-slate-900">
            1. Configure Job-Specific Tailoring
          </h2>
          <div className="mt-4 grid gap-4 md:grid-cols-2">
            <div>
              <label
                htmlFor="target-job-select"
                className="block text-sm font-medium text-slate-700"
              >
                Target Job Posting
              </label>
              <select
                id="target-job-select"
                value={selectedJobId}
                onChange={(e) => setSelectedJobId(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900"
              >
                {jobs.map((job) => (
                  <option key={job.id} value={job.id}>
                    {job.job_title} — {job.company} ({job.location})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <span className="block text-sm font-medium text-slate-700">ATS Resume Template</span>
              <div className="mt-1 grid gap-2 sm:grid-cols-3">
                {templates.map((tpl) => {
                  const selected = selectedTemplateId === tpl.id;
                  return (
                    <button
                      key={tpl.id}
                      type="button"
                      onClick={() => setSelectedTemplateId(tpl.id)}
                      className={`rounded-lg border p-2.5 text-left text-xs transition ${
                        selected
                          ? "border-indigo-600 bg-indigo-50 text-indigo-900"
                          : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                      }`}
                    >
                      <div className="font-semibold">{tpl.name}</div>
                      <div className="mt-0.5 line-clamp-2 text-[11px] text-slate-500">
                        {tpl.description}
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          </div>

          <div className="mt-5 flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={handleGenerate}
              disabled={generating || !selectedJobId}
              className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              {generating ? "Generating & Verifying..." : "Generate Tailored Resume (PDF & DOCX)"}
            </button>

            {history.length > 0 && (
              <div className="flex items-center gap-2 text-xs text-slate-600">
                <label htmlFor="history-select" className="font-medium">
                  Saved Versions:
                </label>
                <select
                  id="history-select"
                  value={activeResume?.id || ""}
                  onChange={(e) => {
                    const found = history.find((item) => item.id === e.target.value);
                    if (found) setActiveResume(found);
                  }}
                  className="rounded-md border border-slate-300 px-2 py-1 text-xs text-slate-800"
                >
                  {history.map((item) => {
                    const j = jobMap.get(item.job_posting_id);
                    return (
                      <option key={item.id} value={item.id}>
                        {j ? `${j.job_title} (${j.company})` : item.job_posting_id.slice(0, 8)} ·{" "}
                        {item.template_id}
                      </option>
                    );
                  })}
                </select>
              </div>
            )}
          </div>
        </section>

        {activeResume && (
          <>
            <section
              aria-label="Factual Consistency and Export"
              className="mt-6 rounded-xl border border-emerald-200 bg-emerald-50/60 p-6 shadow-sm"
            >
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="rounded-full bg-emerald-600 px-2.5 py-0.5 text-xs font-semibold text-white">
                      Factual Consistency Verified
                    </span>
                    <span className="text-xs font-medium text-slate-600">
                      Template: {activeResume.template_id}
                      {activeJob ? ` · Target: ${activeJob.job_title} at ${activeJob.company}` : ""}
                    </span>
                  </div>
                  <p className="mt-1.5 text-xs text-slate-700">
                    Validated {activeResume.validation_report.checked_items} claims, dates, skills,
                    and credentials against your verified candidate profile.{" "}
                    {activeResume.validation_report.rejected_claims.length} hallucinations detected.
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => handleDownload("pdf")}
                    className="rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
                  >
                    Download PDF ({activeResume.pdf_size_bytes ?? 0} B)
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDownload("docx")}
                    className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-50"
                  >
                    Download DOCX ({activeResume.docx_size_bytes ?? 0} B)
                  </button>
                </div>
              </div>
            </section>

            <section
              aria-label="Resume Version Comparison and Diff View"
              className="mt-6 rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
            >
              <h2 className="text-lg font-semibold text-slate-900">
                2. Side-by-Side Comparison & Visual Diff
              </h2>

              <div className="mt-4">
                <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Emphasized Keywords
                </h3>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {activeResume.diff_summary.emphasized_keywords.length > 0 ? (
                    activeResume.diff_summary.emphasized_keywords.map((kw) => (
                      <span
                        key={kw}
                        className="rounded-full bg-indigo-100 px-2.5 py-0.5 text-xs font-medium text-indigo-800"
                      >
                        {kw}
                      </span>
                    ))
                  ) : (
                    <span className="text-xs text-slate-500">
                      Add technical skills to your profile to highlight matched keywords.
                    </span>
                  )}
                </div>
              </div>

              <div className="mt-6">
                <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Modified Summary Visual Diff
                </h3>
                <div className="mt-2 rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm leading-relaxed">
                  {activeResume.diff_summary.summary_diff.tokens.map((tok, idx) => {
                    if (tok.type === "insert") {
                      return (
                        <span
                          key={idx}
                          className="mx-0.5 rounded bg-emerald-100 px-1 font-medium text-emerald-900"
                        >
                          +{tok.text}
                        </span>
                      );
                    }
                    if (tok.type === "delete") {
                      return (
                        <span
                          key={idx}
                          className="mx-0.5 rounded bg-rose-100 px-1 text-rose-800 line-through"
                        >
                          {tok.text}
                        </span>
                      );
                    }
                    return (
                      <span key={idx} className="mx-0.5 text-slate-800">
                        {tok.text}
                      </span>
                    );
                  })}
                </div>
              </div>

              <div className="mt-6 grid gap-6 md:grid-cols-2">
                <div className="rounded-lg border border-slate-200 p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Baseline Verified Profile
                  </h3>
                  <p className="mt-2 text-xs font-medium text-slate-700">Section Order:</p>
                  <div className="mt-1 flex flex-wrap gap-1">
                    {activeResume.diff_summary.section_order_changes.baseline_order.map((sec) => (
                      <span
                        key={sec}
                        className="rounded bg-slate-100 px-2 py-0.5 text-xs capitalize text-slate-700"
                      >
                        {sec}
                      </span>
                    ))}
                  </div>
                  <p className="mt-3 text-xs font-medium text-slate-700">Baseline Summary:</p>
                  <p className="mt-1 text-xs text-slate-600">
                    {activeResume.diff_summary.summary_diff.baseline_summary ||
                      "(No baseline summary provided)"}
                  </p>
                  <p className="mt-3 text-xs font-medium text-slate-700">Technical Skills Order:</p>
                  <p className="mt-1 text-xs text-slate-600">
                    {activeResume.diff_summary.skills_diff.baseline_technical_skills.join(", ") ||
                      "None"}
                  </p>
                </div>

                <div className="rounded-lg border border-indigo-200 bg-indigo-50/30 p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-indigo-700">
                    Tailored Job-Specific Version ({activeResume.template_id})
                  </h3>
                  <p className="mt-2 text-xs font-medium text-slate-700">
                    Reordered Sections{" "}
                    {activeResume.diff_summary.section_order_changes.reordered
                      ? "(Reordered)"
                      : "(Standard)"}
                    :
                  </p>
                  <div className="mt-1 flex flex-wrap gap-1">
                    {activeResume.diff_summary.section_order_changes.movements.map((mv) => (
                      <span
                        key={mv.section}
                        className={`rounded px-2 py-0.5 text-xs capitalize ${
                          mv.moved
                            ? "bg-amber-100 font-semibold text-amber-900"
                            : "bg-indigo-100 text-indigo-800"
                        }`}
                      >
                        {mv.section}
                        {mv.moved ? " (moved)" : ""}
                      </span>
                    ))}
                  </div>
                  <p className="mt-3 text-xs font-medium text-slate-700">Tailored Summary:</p>
                  <p className="mt-1 text-xs text-slate-800">
                    {activeResume.diff_summary.summary_diff.tailored_summary}
                  </p>
                  <p className="mt-3 text-xs font-medium text-slate-700">
                    Prioritized Technical Skills:
                  </p>
                  <p className="mt-1 text-xs text-slate-800">
                    {activeResume.diff_summary.skills_diff.tailored_technical_skills.join(", ") ||
                      "None"}
                  </p>
                </div>
              </div>
            </section>
          </>
        )}
      </main>
    </div>
  );
}

export default function ResumesPage() {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center text-sm text-slate-600">
          Loading Resume Studio...
        </div>
      }
    >
      <ResumeStudioContent />
    </Suspense>
  );
}
