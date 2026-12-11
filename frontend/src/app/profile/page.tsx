"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Navbar } from "@/components/Navbar";
import {
  ApiError,
  apiFetch,
  CandidateProfile,
  CertificationItem,
  clearAuthSession,
  EducationItem,
  EmploymentItem,
  getAccessToken,
  ProjectItem,
  UserInfo,
} from "@/lib/api";

function splitCsv(value: string): string[] {
  return value
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
}

export default function ProfilePage() {
  const router = useRouter();
  const [user, setUser] = useState<UserInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [location, setLocation] = useState("");
  const [linkedinUrl, setLinkedinUrl] = useState("");
  const [portfolioUrl, setPortfolioUrl] = useState("");
  const [currentJobTitle, setCurrentJobTitle] = useState("");
  const [experienceLevel, setExperienceLevel] = useState("Mid-Level");
  const [summary, setSummary] = useState("");
  const [targetRolesInput, setTargetRolesInput] = useState("");
  const [technicalSkillsInput, setTechnicalSkillsInput] = useState("");
  const [softSkillsInput, setSoftSkillsInput] = useState("");
  const [expectedSalaryMin, setExpectedSalaryMin] = useState("");
  const [expectedSalaryMax, setExpectedSalaryMax] = useState("");
  const [salaryCurrency, setSalaryCurrency] = useState("USD");
  const [noticePeriodDays, setNoticePeriodDays] = useState("");
  const [workplacePreference, setWorkplacePreference] = useState<"remote" | "hybrid" | "onsite">(
    "remote"
  );

  const [employmentHistory, setEmploymentHistory] = useState<EmploymentItem[]>([]);
  const [education, setEducation] = useState<EducationItem[]>([]);
  const [certifications, setCertifications] = useState<CertificationItem[]>([]);
  const [projects, setProjects] = useState<ProjectItem[]>([]);

  useEffect(() => {
    if (!getAccessToken()) {
      router.replace("/login");
      return;
    }

    Promise.all([
      apiFetch<UserInfo>("/api/v1/auth/me"),
      apiFetch<CandidateProfile>("/api/v1/profile"),
    ])
      .then(([me, prof]) => {
        setUser(me);
        setFullName(prof.full_name || "");
        setPhone(prof.phone || "");
        setLocation(prof.location || "");
        setLinkedinUrl(prof.linkedin_url || "");
        setPortfolioUrl(prof.portfolio_url || "");
        setCurrentJobTitle(prof.current_job_title || "");
        setExperienceLevel(prof.experience_level || "Mid-Level");
        setSummary(prof.summary || "");
        setTargetRolesInput((prof.target_roles || []).join(", "));
        setTechnicalSkillsInput((prof.technical_skills || []).join(", "));
        setSoftSkillsInput((prof.soft_skills || []).join(", "));
        setExpectedSalaryMin(
          prof.expected_salary_min !== null ? String(prof.expected_salary_min) : ""
        );
        setExpectedSalaryMax(
          prof.expected_salary_max !== null ? String(prof.expected_salary_max) : ""
        );
        setSalaryCurrency(prof.salary_currency || "USD");
        setNoticePeriodDays(
          prof.notice_period_days !== null ? String(prof.notice_period_days) : ""
        );
        setWorkplacePreference(prof.workplace_preference || "remote");
        setEmploymentHistory(prof.employment_history || []);
        setEducation(prof.education || []);
        setCertifications(prof.certifications || []);
        setProjects(prof.projects || []);
      })
      .catch(() => {
        clearAuthSession();
        router.replace("/login");
      })
      .finally(() => setLoading(false));
  }, [router]);

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setStatusMessage(null);
    setErrorMessage(null);

    try {
      const payload = {
        full_name: fullName || null,
        phone: phone || null,
        location: location || null,
        linkedin_url: linkedinUrl || null,
        portfolio_url: portfolioUrl || null,
        current_job_title: currentJobTitle || null,
        experience_level: experienceLevel || null,
        summary: summary || null,
        target_roles: splitCsv(targetRolesInput),
        technical_skills: splitCsv(technicalSkillsInput),
        soft_skills: splitCsv(softSkillsInput),
        employment_history: employmentHistory,
        education,
        certifications,
        projects,
        expected_salary_min: expectedSalaryMin ? Number(expectedSalaryMin) : null,
        expected_salary_max: expectedSalaryMax ? Number(expectedSalaryMax) : null,
        salary_currency: salaryCurrency || "USD",
        notice_period_days: noticePeriodDays ? Number(noticePeriodDays) : null,
        workplace_preference: workplacePreference,
      };

      await apiFetch<CandidateProfile>("/api/v1/profile", {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      setStatusMessage("Profile saved successfully.");
    } catch (err) {
      setErrorMessage(err instanceof ApiError ? err.message : "Failed to save profile");
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-slate-600">
        Loading profile...
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar user={user} />
      <main className="mx-auto max-w-4xl px-4 py-8">
        <h1 className="text-2xl font-bold text-slate-900">Candidate Career Profile</h1>
        <p className="mt-1 text-sm text-slate-600">
          Verified baseline data used for job matching and factual resume tailoring.
        </p>

        {statusMessage && (
          <div className="mt-4 rounded-md border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
            {statusMessage}
          </div>
        )}
        {errorMessage && (
          <div className="mt-4 rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {errorMessage}
          </div>
        )}

        <form onSubmit={handleSave} className="mt-6 space-y-6">
          <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-lg font-semibold text-slate-900">Contact & Identity</h2>
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-sm font-medium text-slate-700">Full Name</label>
                <input
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700">Phone</label>
                <input
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700">Location</label>
                <input
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  placeholder="San Francisco, CA"
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700">Current Job Title</label>
                <input
                  value={currentJobTitle}
                  onChange={(e) => setCurrentJobTitle(e.target.value)}
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700">LinkedIn URL</label>
                <input
                  value={linkedinUrl}
                  onChange={(e) => setLinkedinUrl(e.target.value)}
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700">Portfolio URL</label>
                <input
                  value={portfolioUrl}
                  onChange={(e) => setPortfolioUrl(e.target.value)}
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>
            <div className="mt-4">
              <label className="block text-sm font-medium text-slate-700">Professional Summary</label>
              <textarea
                rows={3}
                value={summary}
                onChange={(e) => setSummary(e.target.value)}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-lg font-semibold text-slate-900">
              Preferences, Compensation & Skills
            </h2>
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-sm font-medium text-slate-700">
                  Target Roles (comma-separated)
                </label>
                <input
                  value={targetRolesInput}
                  onChange={(e) => setTargetRolesInput(e.target.value)}
                  placeholder="Backend Engineer, AI Platform Engineer"
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700">
                  Workplace Preference
                </label>
                <select
                  value={workplacePreference}
                  onChange={(e) =>
                    setWorkplacePreference(e.target.value as "remote" | "hybrid" | "onsite")
                  }
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value="remote">Remote</option>
                  <option value="hybrid">Hybrid</option>
                  <option value="onsite">Onsite</option>
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700">
                  Expected Salary Min ({salaryCurrency})
                </label>
                <input
                  type="number"
                  value={expectedSalaryMin}
                  onChange={(e) => setExpectedSalaryMin(e.target.value)}
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700">
                  Expected Salary Max ({salaryCurrency})
                </label>
                <input
                  type="number"
                  value={expectedSalaryMax}
                  onChange={(e) => setExpectedSalaryMax(e.target.value)}
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700">
                  Notice Period (Days)
                </label>
                <input
                  type="number"
                  value={noticePeriodDays}
                  onChange={(e) => setNoticePeriodDays(e.target.value)}
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700">Experience Level</label>
                <select
                  value={experienceLevel}
                  onChange={(e) => setExperienceLevel(e.target.value)}
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value="Fresher">Fresher / Recent Graduate</option>
                  <option value="Junior">Junior</option>
                  <option value="Mid-Level">Mid-Level</option>
                  <option value="Senior">Senior</option>
                  <option value="Staff+">Staff / Principal</option>
                </select>
              </div>
            </div>

            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-sm font-medium text-slate-700">
                  Technical Skills (comma-separated)
                </label>
                <input
                  value={technicalSkillsInput}
                  onChange={(e) => setTechnicalSkillsInput(e.target.value)}
                  placeholder="Python, FastAPI, PostgreSQL, TypeScript"
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700">
                  Soft Skills (comma-separated)
                </label>
                <input
                  value={softSkillsInput}
                  onChange={(e) => setSoftSkillsInput(e.target.value)}
                  placeholder="Leadership, Communication"
                  className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold text-slate-900">Employment History</h2>
              <button
                type="button"
                onClick={() =>
                  setEmploymentHistory([
                    ...employmentHistory,
                    { company: "", title: "", start_date: "2023-01", is_current: true },
                  ])
                }
                className="rounded-md border border-slate-300 px-3 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                + Add Role
              </button>
            </div>
            <div className="mt-4 space-y-3">
              {employmentHistory.map((item, idx) => (
                <div key={idx} className="grid gap-3 rounded-lg border border-slate-200 p-3 sm:grid-cols-3">
                  <input
                    placeholder="Company"
                    value={item.company}
                    onChange={(e) => {
                      const next = [...employmentHistory];
                      next[idx] = { ...item, company: e.target.value };
                      setEmploymentHistory(next);
                    }}
                    className="rounded-md border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                  <input
                    placeholder="Job Title"
                    value={item.title}
                    onChange={(e) => {
                      const next = [...employmentHistory];
                      next[idx] = { ...item, title: e.target.value };
                      setEmploymentHistory(next);
                    }}
                    className="rounded-md border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                  <div className="flex gap-2">
                    <input
                      placeholder="Start (YYYY-MM)"
                      value={item.start_date}
                      onChange={(e) => {
                        const next = [...employmentHistory];
                        next[idx] = { ...item, start_date: e.target.value };
                        setEmploymentHistory(next);
                      }}
                      className="w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-sm"
                    />
                    <button
                      type="button"
                      onClick={() =>
                        setEmploymentHistory(employmentHistory.filter((_, i) => i !== idx))
                      }
                      className="rounded-md px-2 text-xs text-red-600 hover:bg-red-50"
                    >
                      Remove
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold text-slate-900">Education & Certifications</h2>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() =>
                    setEducation([...education, { institution: "", degree: "" }])
                  }
                  className="rounded-md border border-slate-300 px-3 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  + Add Education
                </button>
                <button
                  type="button"
                  onClick={() =>
                    setCertifications([...certifications, { name: "", issuer: "" }])
                  }
                  className="rounded-md border border-slate-300 px-3 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  + Add Certification
                </button>
              </div>
            </div>
            <div className="mt-4 space-y-3">
              {education.map((edu, idx) => (
                <div key={idx} className="grid gap-3 rounded-lg border border-slate-200 p-3 sm:grid-cols-3">
                  <input
                    placeholder="Institution"
                    value={edu.institution}
                    onChange={(e) => {
                      const next = [...education];
                      next[idx] = { ...edu, institution: e.target.value };
                      setEducation(next);
                    }}
                    className="rounded-md border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                  <input
                    placeholder="Degree"
                    value={edu.degree}
                    onChange={(e) => {
                      const next = [...education];
                      next[idx] = { ...edu, degree: e.target.value };
                      setEducation(next);
                    }}
                    className="rounded-md border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                  <button
                    type="button"
                    onClick={() => setEducation(education.filter((_, i) => i !== idx))}
                    className="justify-self-end rounded-md px-2 text-xs text-red-600 hover:bg-red-50"
                  >
                    Remove
                  </button>
                </div>
              ))}

              {certifications.map((cert, idx) => (
                <div key={idx} className="grid gap-3 rounded-lg border border-slate-200 p-3 sm:grid-cols-3">
                  <input
                    placeholder="Certification Name"
                    value={cert.name}
                    onChange={(e) => {
                      const next = [...certifications];
                      next[idx] = { ...cert, name: e.target.value };
                      setCertifications(next);
                    }}
                    className="rounded-md border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                  <input
                    placeholder="Issuer"
                    value={cert.issuer || ""}
                    onChange={(e) => {
                      const next = [...certifications];
                      next[idx] = { ...cert, issuer: e.target.value };
                      setCertifications(next);
                    }}
                    className="rounded-md border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                  <button
                    type="button"
                    onClick={() =>
                      setCertifications(certifications.filter((_, i) => i !== idx))
                    }
                    className="justify-self-end rounded-md px-2 text-xs text-red-600 hover:bg-red-50"
                  >
                    Remove
                  </button>
                </div>
              ))}
            </div>
          </section>

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={saving}
              className="rounded-lg bg-indigo-600 px-6 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-60"
            >
              {saving ? "Saving..." : "Save Profile"}
            </button>
          </div>
        </form>
      </main>
    </div>
  );
}
