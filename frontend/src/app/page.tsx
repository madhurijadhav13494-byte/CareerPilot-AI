import Link from "next/link";
import { ThemeToggle } from "@/components/ThemeToggle";

export default function HomePage() {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 transition-colors dark:bg-slate-950 dark:text-slate-100">
      <header className="border-b border-slate-200/80 bg-white/90 backdrop-blur dark:border-slate-800 dark:bg-slate-900/90">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link href="/" className="flex items-center gap-2.5 whitespace-nowrap">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-xs font-bold tracking-tight text-white shadow-sm">
              CP
            </span>
            <span className="text-base font-bold tracking-tight text-slate-900 dark:text-white">
              CareerPilot AI
            </span>
          </Link>
          <div className="flex items-center gap-3">
            <Link
              href="/jobs"
              className="whitespace-nowrap rounded-lg px-3 py-1.5 text-sm font-medium text-slate-600 transition-colors hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-white"
            >
              Jobs
            </Link>
            <ThemeToggle showLabel />
          </div>
        </div>
      </header>

      <main className="mx-auto flex max-w-7xl flex-col items-center justify-center px-4 py-16 sm:px-6 sm:py-24 lg:px-8">
        <div className="max-w-3xl text-center">
          <span className="inline-flex items-center rounded-full border border-indigo-200 bg-indigo-50 px-3.5 py-1 text-xs font-semibold uppercase tracking-wider text-indigo-700 dark:border-indigo-800/80 dark:bg-indigo-950/70 dark:text-indigo-300">
            Approval-First Career Automation
          </span>
          <h1 className="mt-6 text-4xl font-bold tracking-tight text-slate-900 dark:text-white sm:text-5xl">
            CareerPilot AI
          </h1>
          <p className="mt-5 text-lg leading-relaxed text-slate-600 dark:text-slate-300">
            Centralized career profile management, explainable job matching, tailored resumes,
            and recruiter outreach under your explicit control.
          </p>
          <div className="mt-9 flex flex-wrap justify-center gap-3.5">
            <Link
              href="/jobs"
              className="rounded-lg bg-emerald-600 px-6 py-3 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-emerald-700"
            >
              Browse Verified Jobs
            </Link>
            <Link
              href="/register"
              className="rounded-lg bg-indigo-600 px-6 py-3 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-indigo-700"
            >
              Create Candidate Account
            </Link>
            <Link
              href="/login"
              className="rounded-lg border border-slate-300 bg-white px-6 py-3 text-sm font-semibold text-slate-700 shadow-sm transition-colors hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
            >
              Sign In
            </Link>
          </div>
        </div>

        <section className="mt-16 grid w-full max-w-5xl gap-6 sm:grid-cols-3">
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-indigo-600 dark:text-indigo-400">
              Verified Discovery
            </h2>
            <p className="mt-2 text-base font-semibold text-slate-900 dark:text-white">
              Explainable Job Matching
            </p>
            <p className="mt-1.5 text-sm text-slate-600 dark:text-slate-400">
              Deduplicated opportunities from Greenhouse, Lever, and Adzuna with transparent skill
              compatibility breakdowns.
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-indigo-600 dark:text-indigo-400">
              Resume Studio
            </h2>
            <p className="mt-2 text-base font-semibold text-slate-900 dark:text-white">
              Factual ATS Tailoring
            </p>
            <p className="mt-1.5 text-sm text-slate-600 dark:text-slate-400">
              Side-by-side resume diffing, keyword emphasis, and clean PDF/DOCX export grounded in
              your verified profile.
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-indigo-600 dark:text-indigo-400">
              Human-in-the-Loop
            </h2>
            <p className="mt-2 text-base font-semibold text-slate-900 dark:text-white">
              Approval-Gated Outreach
            </p>
            <p className="mt-1.5 text-sm text-slate-600 dark:text-slate-400">
              Review every application packet, recruiter message, and orchestrator action before
              anything is dispatched.
            </p>
          </div>
        </section>
      </main>
    </div>
  );
}
