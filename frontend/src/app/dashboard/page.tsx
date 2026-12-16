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
      <div className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-600 dark:bg-slate-950 dark:text-slate-400">
        Loading workspace...
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 transition-colors dark:bg-slate-950">
      <Navbar user={user} />
      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <div className="border-b border-slate-200 pb-5 dark:border-slate-800">
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Welcome{user?.full_name ? `, ${user.full_name}` : ""}
          </h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Manage your verified career profile and account security.
          </p>
        </div>

        <div className="mt-6 grid gap-6 md:grid-cols-2 lg:grid-cols-3">
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm transition-shadow hover:shadow-md dark:border-slate-800 dark:bg-slate-900">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Account Role
            </h2>
            <p className="mt-2 text-xl font-bold text-slate-900 dark:text-white">
              {user?.role === "platform_admin" ? "Platform Administrator" : "Candidate"}
            </p>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              Email verified: {user?.is_email_verified ? "Yes" : "Pending"}
            </p>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm transition-shadow hover:shadow-md dark:border-slate-800 dark:bg-slate-900">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Career Profile
            </h2>
            <p className="mt-2 text-xl font-bold text-slate-900 dark:text-white">
              {profile?.current_job_title || "Not set yet"}
            </p>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              Workplace: {profile?.workplace_preference || "remote"} ·{" "}
              {profile?.technical_skills.length ?? 0} technical skills
            </p>
            <Link
              href="/profile"
              className="mt-4 inline-block text-sm font-medium text-indigo-600 hover:underline dark:text-indigo-400"
            >
              Edit Candidate Profile &rarr;
            </Link>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm transition-shadow hover:shadow-md dark:border-slate-800 dark:bg-slate-900">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Job Discovery
            </h2>
            <p className="mt-2 text-xl font-bold text-slate-900 dark:text-white">
              Verified Job Feed
            </p>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              Search deduplicated, active opportunities from Adzuna, Greenhouse, Lever, and
              authorized feeds.
            </p>
            <Link
              href="/jobs"
              className="mt-4 inline-block text-sm font-medium text-indigo-600 hover:underline dark:text-indigo-400"
            >
              Browse Verified Jobs &rarr;
            </Link>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm transition-shadow hover:shadow-md dark:border-slate-800 dark:bg-slate-900">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Resume Studio
            </h2>
            <p className="mt-2 text-xl font-bold text-slate-900 dark:text-white">
              AI Tailored Resumes
            </p>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              Generate ATS-optimized PDF and DOCX resumes with factual verification and visual diff.
            </p>
            <Link
              href="/resumes"
              className="mt-4 inline-block text-sm font-medium text-indigo-600 hover:underline dark:text-indigo-400"
            >
              Open Resume Studio &rarr;
            </Link>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm transition-shadow hover:shadow-md dark:border-slate-800 dark:bg-slate-900">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Career Analytics
            </h2>
            <p className="mt-2 text-xl font-bold text-slate-900 dark:text-white">
              Pipeline &amp; Outreach
            </p>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              Track applied-to-interview conversion, recruiter response rates, source efficacy, and
              AI strategy recommendations.
            </p>
            <Link
              href="/analytics"
              className="mt-4 inline-block text-sm font-medium text-indigo-600 hover:underline dark:text-indigo-400"
            >
              Open Analytics Dashboard &rarr;
            </Link>
          </div>

          {user?.role === "platform_admin" && (
            <div className="rounded-xl border border-indigo-200 bg-indigo-50 p-6 shadow-sm transition-shadow hover:shadow-md dark:border-indigo-900/60 dark:bg-indigo-950/40">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-indigo-700 dark:text-indigo-300">
                Administration
              </h2>
              <p className="mt-2 text-xl font-bold text-slate-900 dark:text-white">
                System Controls
              </p>
              <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">
                Configure AI providers, job feeds, system settings, and audit logs.
              </p>
              <Link
                href="/admin"
                className="mt-4 inline-block text-sm font-medium text-indigo-700 hover:underline dark:text-indigo-300"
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
