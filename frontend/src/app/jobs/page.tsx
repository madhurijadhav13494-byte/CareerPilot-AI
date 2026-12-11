"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Navbar } from "@/components/Navbar";
import {
  apiFetch,
  CandidateProfile,
  getAccessToken,
  JobCompatibility,
  JobMatchListResponse,
  JobPosting,
  JobSearchResponse,
  UserInfo,
} from "@/lib/api";

function formatSalary(job: JobPosting): string {
  if (!job.salary_min && !job.salary_max) return "Compensation not listed";
  const fmt = (n: number) => `$${Math.round(n / 1000)}k`;
  if (job.salary_min && job.salary_max) return `${fmt(job.salary_min)} - ${fmt(job.salary_max)}`;
  if (job.salary_min) return `${fmt(job.salary_min)}+`;
  return `Up to ${fmt(job.salary_max!)}`;
}

export default function JobsPage() {
  const [user, setUser] = useState<UserInfo | null>(null);
  const [jobs, setJobs] = useState<JobPosting[]>([]);
  const [compatibilityByJobId, setCompatibilityByJobId] = useState<
    Record<string, JobCompatibility>
  >({});
  const [total, setTotal] = useState(0);
  const [selectedJob, setSelectedJob] = useState<JobPosting | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [q, setQ] = useState("");
  const [role, setRole] = useState("");
  const [location, setLocation] = useState("");
  const [salaryMin, setSalaryMin] = useState("");
  const [experienceLevel, setExperienceLevel] = useState("");
  const [workplaceType, setWorkplaceType] = useState("");
  const [sourceProvider, setSourceProvider] = useState("");

  const fetchJobs = useCallback(
    async (overrides?: {
      q?: string;
      role?: string;
      location?: string;
      salaryMin?: string;
      experienceLevel?: string;
      workplaceType?: string;
      sourceProvider?: string;
    }) => {
      setLoading(true);
      setError(null);
      try {
        const params = new URLSearchParams();
        const vQ = overrides?.q ?? q;
        const vRole = overrides?.role ?? role;
        const vLoc = overrides?.location ?? location;
        const vSal = overrides?.salaryMin ?? salaryMin;
        const vExp = overrides?.experienceLevel ?? experienceLevel;
        const vWork = overrides?.workplaceType ?? workplaceType;
        const vProv = overrides?.sourceProvider ?? sourceProvider;

        if (vQ.trim()) params.set("q", vQ.trim());
        if (vRole.trim()) params.set("role", vRole.trim());
        if (vLoc.trim()) params.set("location", vLoc.trim());
        if (vSal.trim()) params.set("salary_min", vSal.trim());
        if (vExp) params.set("experience_level", vExp);
        if (vWork) params.set("workplace_type", vWork);
        if (vProv) params.set("source_provider", vProv);

        const qs = params.toString();
        const hasToken = Boolean(getAccessToken());
        if (hasToken) {
          const matchData = await apiFetch<JobMatchListResponse>(
            `/api/v1/jobs/matches${qs ? `?${qs}` : ""}`
          );
          const nextJobs = matchData.items.map((item) => item.job);
          const nextCompat: Record<string, JobCompatibility> = {};
          for (const item of matchData.items) {
            nextCompat[item.job.id] = item.compatibility;
          }
          setJobs(nextJobs);
          setCompatibilityByJobId(nextCompat);
          setTotal(matchData.total);
          setSelectedJob((prev) =>
            prev && nextJobs.some((j) => j.id === prev.id) ? prev : (nextJobs[0] ?? null)
          );
        } else {
          const data = await apiFetch<JobSearchResponse>(`/api/v1/jobs${qs ? `?${qs}` : ""}`);
          setJobs(data.items);
          setCompatibilityByJobId({});
          setTotal(data.total);
          setSelectedJob((prev) =>
            prev && data.items.some((j) => j.id === prev.id) ? prev : (data.items[0] ?? null)
          );
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load jobs");
      } finally {
        setLoading(false);
      }
    },
    [q, role, location, salaryMin, experienceLevel, workplaceType, sourceProvider]
  );

  useEffect(() => {
    if (getAccessToken()) {
      apiFetch<UserInfo>("/api/v1/auth/me")
        .then(setUser)
        .catch(() => setUser(null));
    }
    fetchJobs();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function handleSearch(e: FormEvent) {
    e.preventDefault();
    fetchJobs();
  }

  function handleReset() {
    setQ("");
    setRole("");
    setLocation("");
    setSalaryMin("");
    setExperienceLevel("");
    setWorkplaceType("");
    setSourceProvider("");
    fetchJobs({
      q: "",
      role: "",
      location: "",
      salaryMin: "",
      experienceLevel: "",
      workplaceType: "",
      sourceProvider: "",
    });
  }

  async function handleMatchProfile() {
    try {
      const profile = await apiFetch<CandidateProfile>("/api/v1/profile");
      const nextRole = profile.target_roles[0] || profile.current_job_title || "";
      const nextLoc = profile.location || "";
      const nextSal = profile.expected_salary_min ? String(profile.expected_salary_min) : "";
      const nextWork = profile.workplace_preference || "";
      const nextExp = profile.experience_level || "";

      setRole(nextRole);
      setLocation(nextLoc);
      setSalaryMin(nextSal);
      setWorkplaceType(nextWork);
      setExperienceLevel(nextExp);

      await fetchJobs({
        q: "",
        role: nextRole,
        location: nextLoc,
        salaryMin: nextSal,
        workplaceType: nextWork,
        experienceLevel: nextExp,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load profile preferences");
    }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar user={user} />
      <main className="mx-auto max-w-6xl px-4 py-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Verified Job Discovery</h1>
            <p className="mt-1 text-sm text-slate-600">
              Aggregated, deduplicated, and active opportunities from official APIs and authorized
              feeds.
            </p>
          </div>
          {user && (
            <button
              type="button"
              onClick={handleMatchProfile}
              className="rounded-lg border border-indigo-200 bg-indigo-50 px-4 py-2 text-sm font-semibold text-indigo-700 hover:bg-indigo-100"
            >
              Match My Profile
            </button>
          )}
        </div>

        <form
          onSubmit={handleSearch}
          className="mt-6 grid gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:grid-cols-2 lg:grid-cols-4"
        >
          <div>
            <label htmlFor="job-q" className="block text-xs font-medium text-slate-600">
              Keywords
            </label>
            <input
              id="job-q"
              type="text"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Python, FastAPI, Acme..."
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
            />
          </div>

          <div>
            <label htmlFor="job-role" className="block text-xs font-medium text-slate-600">
              Role
            </label>
            <input
              id="job-role"
              type="text"
              value={role}
              onChange={(e) => setRole(e.target.value)}
              placeholder="Backend Engineer"
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
            />
          </div>

          <div>
            <label htmlFor="job-location" className="block text-xs font-medium text-slate-600">
              Location
            </label>
            <input
              id="job-location"
              type="text"
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              placeholder="New York, Remote..."
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
            />
          </div>

          <div>
            <label htmlFor="job-salary" className="block text-xs font-medium text-slate-600">
              Minimum Salary (USD)
            </label>
            <input
              id="job-salary"
              type="number"
              min={0}
              step={5000}
              value={salaryMin}
              onChange={(e) => setSalaryMin(e.target.value)}
              placeholder="120000"
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
            />
          </div>

          <div>
            <label htmlFor="job-experience" className="block text-xs font-medium text-slate-600">
              Experience Level
            </label>
            <select
              id="job-experience"
              value={experienceLevel}
              onChange={(e) => setExperienceLevel(e.target.value)}
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
            >
              <option value="">All Levels</option>
              <option value="entry">Entry</option>
              <option value="mid">Mid</option>
              <option value="senior">Senior</option>
              <option value="lead">Lead / Staff</option>
            </select>
          </div>

          <div>
            <label htmlFor="job-workplace" className="block text-xs font-medium text-slate-600">
              Workplace Preference
            </label>
            <select
              id="job-workplace"
              value={workplaceType}
              onChange={(e) => setWorkplaceType(e.target.value)}
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
            >
              <option value="">All Workplaces</option>
              <option value="remote">Remote</option>
              <option value="hybrid">Hybrid</option>
              <option value="onsite">Onsite</option>
            </select>
          </div>

          <div>
            <label htmlFor="job-provider" className="block text-xs font-medium text-slate-600">
              Source Provider
            </label>
            <select
              id="job-provider"
              value={sourceProvider}
              onChange={(e) => setSourceProvider(e.target.value)}
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
            >
              <option value="">All Verified Providers</option>
              <option value="adzuna">Adzuna</option>
              <option value="greenhouse">Greenhouse</option>
              <option value="lever">Lever</option>
              <option value="authorized_feed">Authorized Feed</option>
            </select>
          </div>

          <div className="flex items-end gap-2">
            <button
              type="submit"
              className="flex-1 rounded-md bg-indigo-600 px-4 py-1.5 text-sm font-semibold text-white hover:bg-indigo-700"
            >
              Filter Jobs
            </button>
            <button
              type="button"
              onClick={handleReset}
              className="rounded-md border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Reset
            </button>
          </div>
        </form>

        {error && (
          <div className="mt-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {error}
          </div>
        )}

        <div className="mt-4 text-sm text-slate-600">
          {loading ? "Searching active jobs..." : `Showing ${jobs.length} of ${total} active jobs`}
        </div>

        <div className="mt-4 grid gap-6 lg:grid-cols-5">
          <div className="space-y-3 lg:col-span-2">
            {!loading && jobs.length === 0 ? (
              <div className="rounded-xl border border-slate-200 bg-white p-6 text-center text-sm text-slate-500">
                No active jobs match your current filters.
              </div>
            ) : (
              jobs.map((job) => {
                const isSelected = selectedJob?.id === job.id;
                const compat = compatibilityByJobId[job.id];
                return (
                  <button
                    key={job.id}
                    type="button"
                    onClick={() => setSelectedJob(job)}
                    className={`w-full rounded-xl border p-4 text-left transition ${
                      isSelected
                        ? "border-indigo-500 bg-indigo-50/40 shadow-sm"
                        : "border-slate-200 bg-white hover:border-slate-300"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <h2 className="font-semibold text-slate-900">{job.job_title}</h2>
                      <div className="flex shrink-0 items-center gap-1.5">
                        {compat && (
                          <span className="rounded-full bg-indigo-100 px-2 py-0.5 text-xs font-semibold text-indigo-800">
                            {compat.overall_score}% Match
                          </span>
                        )}
                        <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium capitalize text-slate-700">
                          {job.workplace_type}
                        </span>
                      </div>
                    </div>
                    <p className="mt-1 text-sm font-medium text-slate-700">{job.company}</p>
                    <p className="mt-0.5 text-xs text-slate-500">
                      {job.location} · {formatSalary(job)}
                    </p>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      <span className="rounded bg-indigo-50 px-2 py-0.5 text-[11px] font-medium capitalize text-indigo-700">
                        {job.experience_level}
                      </span>
                      <span className="rounded bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
                        {job.source_provider}
                      </span>
                    </div>
                  </button>
                );
              })
            )}
          </div>

          <div className="lg:col-span-3">
            {selectedJob ? (
              <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
                <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 pb-4">
                  <div>
                    <h2 className="text-xl font-bold text-slate-900">{selectedJob.job_title}</h2>
                    <p className="mt-1 text-sm font-medium text-slate-700">
                      {selectedJob.company} · {selectedJob.location}
                    </p>
                    <p className="mt-1 text-xs text-slate-500">
                      Posted {new Date(selectedJob.posting_date).toLocaleDateString()} · Source:{" "}
                      <span className="font-medium">{selectedJob.source_provider}</span>
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {user && (
                      <Link
                        href={`/resumes?jobId=${selectedJob.id}`}
                        className="rounded-lg border border-indigo-600 px-4 py-2 text-sm font-semibold text-indigo-600 hover:bg-indigo-50"
                      >
                        Tailor Resume
                      </Link>
                    )}
                    <a
                      href={selectedJob.original_application_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
                    >
                      Apply on Original Site &rarr;
                    </a>
                  </div>
                </div>

                <div className="mt-4 flex flex-wrap gap-2 text-xs">
                  <span className="rounded-full bg-slate-100 px-3 py-1 font-medium capitalize text-slate-700">
                    Workplace: {selectedJob.workplace_type}
                  </span>
                  <span className="rounded-full bg-indigo-50 px-3 py-1 font-medium capitalize text-indigo-700">
                    Level: {selectedJob.experience_level}
                  </span>
                  <span className="rounded-full bg-emerald-50 px-3 py-1 font-medium text-emerald-700">
                    {formatSalary(selectedJob)}
                  </span>
                </div>

                {compatibilityByJobId[selectedJob.id] && (() => {
                  const compat = compatibilityByJobId[selectedJob.id];
                  return (
                    <section
                      aria-label="Explainable Compatibility Breakdown"
                      className="mt-6 rounded-xl border border-indigo-100 bg-indigo-50/40 p-4"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <h3 className="text-sm font-semibold text-slate-900">
                            Compatibility Score &amp; Match Breakdown
                          </h3>
                          <p className="mt-0.5 text-xs text-slate-600">{compat.summary}</p>
                        </div>
                        <span className="rounded-full bg-indigo-600 px-3 py-1 text-sm font-bold text-white">
                          {compat.overall_score}% ({compat.match_tier})
                        </span>
                      </div>

                      <div className="mt-4 grid gap-3 sm:grid-cols-2">
                        {compat.factors.map((factor) => (
                          <div
                            key={factor.factor}
                            className="rounded-lg border border-slate-200 bg-white p-3"
                          >
                            <div className="flex items-center justify-between gap-2 text-xs font-semibold text-slate-800">
                              <span>
                                {factor.label} ({Math.round(factor.weight * 100)}%)
                              </span>
                              <span className="text-indigo-700">{factor.score}%</span>
                            </div>
                            <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                              <div
                                className="h-full rounded-full bg-indigo-600"
                                style={{ width: `${factor.score}%` }}
                              />
                            </div>
                            <p className="mt-1.5 text-[11px] text-slate-600">
                              {factor.explanation}
                            </p>
                          </div>
                        ))}
                      </div>

                      <div className="mt-4 space-y-2.5 text-xs">
                        <div>
                          <span className="font-semibold text-emerald-800">Matched Skills: </span>
                          {compat.matched_skills.length > 0 ? (
                            <span className="inline-flex flex-wrap gap-1">
                              {compat.matched_skills.map((skill) => (
                                <span
                                  key={skill}
                                  className="rounded bg-emerald-100 px-2 py-0.5 font-medium text-emerald-800"
                                >
                                  {skill}
                                </span>
                              ))}
                            </span>
                          ) : (
                            <span className="text-slate-500">None directly matched yet</span>
                          )}
                        </div>

                        <div>
                          <span className="font-semibold text-amber-800">
                            Partially Matched Skills:{" "}
                          </span>
                          {compat.partially_matched_skills.length > 0 ? (
                            <span className="inline-flex flex-wrap gap-1">
                              {compat.partially_matched_skills.map((skill) => (
                                <span
                                  key={skill}
                                  className="rounded bg-amber-100 px-2 py-0.5 font-medium text-amber-800"
                                >
                                  {skill}
                                </span>
                              ))}
                            </span>
                          ) : (
                            <span className="text-slate-500">None</span>
                          )}
                        </div>

                        <div>
                          <span className="font-semibold text-slate-700">
                            Unmentioned Competencies:{" "}
                          </span>
                          {compat.unmentioned_competencies.length > 0 ? (
                            <span className="inline-flex flex-wrap gap-1">
                              {compat.unmentioned_competencies.map((skill) => (
                                <span
                                  key={skill}
                                  className="rounded bg-slate-200 px-2 py-0.5 font-medium text-slate-700"
                                >
                                  {skill}
                                </span>
                              ))}
                            </span>
                          ) : (
                            <span className="text-slate-500">All identified competencies covered</span>
                          )}
                        </div>

                        {compat.unpopulated_profile_fields.length > 0 && (
                          <p className="rounded bg-white/80 px-2.5 py-1.5 text-[11px] text-slate-600">
                            Note: Unpopulated profile fields (
                            {compat.unpopulated_profile_fields.join(", ")}) are treated neutrally
                            and not penalized as missing skills.
                          </p>
                        )}
                      </div>
                    </section>
                  );
                })()}

                <div className="mt-6">
                  <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
                    Description
                  </h3>
                  <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-slate-700">
                    {selectedJob.description}
                  </p>
                </div>

                {selectedJob.requirements.length > 0 && (
                  <div className="mt-6">
                    <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
                      Requirements
                    </h3>
                    <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-slate-700">
                      {selectedJob.requirements.map((req, idx) => (
                        <li key={idx}>{req}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            ) : (
              <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
                Select a job listing to view full details and application link.
              </div>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}
