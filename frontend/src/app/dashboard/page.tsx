"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Navbar } from "@/components/Navbar";
import { apiFetch, CandidateProfile, clearAuthSession, getAccessToken, UserInfo } from "@/lib/api";

export default function DashboardPage() {
  const router = useRouter();
  const [user, setUser] = useState<UserInfo | null>(null);
  const [profile, setProfile] = useState<CandidateProfile | null>(null);
  const [loading, setLoading] = useState(true);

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
        setProfile(prof);
      })
      .catch(() => {
        clearAuthSession();
        router.replace("/login");
      })
      .finally(() => setLoading(false));
  }, [router]);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-slate-600">
        Loading workspace...
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar user={user} />
      <main className="mx-auto max-w-6xl px-4 py-8">
        <h1 className="text-2xl font-bold text-slate-900">
          Welcome{user?.full_name ? `, ${user.full_name}` : ""}
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Manage your verified career profile and account security.
        </p>

        <div className="mt-6 grid gap-6 md:grid-cols-3">
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
              Account Role
            </h2>
            <p className="mt-2 text-xl font-bold text-slate-900">
              {user?.role === "platform_admin" ? "Platform Administrator" : "Candidate"}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Email verified: {user?.is_email_verified ? "Yes" : "Pending"}
            </p>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
              Career Profile
            </h2>
            <p className="mt-2 text-xl font-bold text-slate-900">
              {profile?.current_job_title || "Not set yet"}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Workplace: {profile?.workplace_preference || "remote"} ·{" "}
              {profile?.technical_skills.length ?? 0} technical skills
            </p>
            <Link
              href="/profile"
              className="mt-4 inline-block text-sm font-medium text-indigo-600 hover:underline"
            >
              Edit Candidate Profile &rarr;
            </Link>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
              Job Discovery
            </h2>
            <p className="mt-2 text-xl font-bold text-slate-900">Verified Job Feed</p>
            <p className="mt-1 text-xs text-slate-500">
              Search deduplicated, active opportunities from Adzuna, Greenhouse, Lever, and
              authorized feeds.
            </p>
            <Link
              href="/jobs"
              className="mt-4 inline-block text-sm font-medium text-indigo-600 hover:underline"
            >
              Browse Verified Jobs &rarr;
            </Link>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
              Resume Studio
            </h2>
            <p className="mt-2 text-xl font-bold text-slate-900">AI Tailored Resumes</p>
            <p className="mt-1 text-xs text-slate-500">
              Generate ATS-optimized PDF and DOCX resumes with factual verification and visual diff.
            </p>
            <Link
              href="/resumes"
              className="mt-4 inline-block text-sm font-medium text-indigo-600 hover:underline"
            >
              Open Resume Studio &rarr;
            </Link>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
              Career Analytics
            </h2>
            <p className="mt-2 text-xl font-bold text-slate-900">Pipeline &amp; Outreach</p>
            <p className="mt-1 text-xs text-slate-500">
              Track applied-to-interview conversion, recruiter response rates, source efficacy, and
              AI strategy recommendations.
            </p>
            <Link
              href="/analytics"
              className="mt-4 inline-block text-sm font-medium text-indigo-600 hover:underline"
            >
              Open Analytics Dashboard &rarr;
            </Link>
          </div>

          {user?.role === "platform_admin" && (
            <div className="rounded-xl border border-indigo-200 bg-indigo-50 p-6 shadow-sm">
              <h2 className="text-sm font-semibold uppercase tracking-wide text-indigo-700">
                Administration
              </h2>
              <p className="mt-2 text-xl font-bold text-slate-900">System Controls</p>
              <p className="mt-1 text-xs text-slate-600">
                Configure AI providers, job feeds, system settings, and audit logs.
              </p>
              <Link
                href="/admin"
                className="mt-4 inline-block text-sm font-medium text-indigo-700 hover:underline"
              >
                Open Admin Console &rarr;
              </Link>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
