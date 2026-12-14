"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { apiFetch, clearAuthSession, getRefreshToken, UserInfo } from "@/lib/api";

interface NavbarProps {
  user: UserInfo | null;
}

export function Navbar({ user }: NavbarProps) {
  const router = useRouter();

  async function handleLogout() {
    const refreshToken = getRefreshToken();
    try {
      await apiFetch("/api/v1/auth/logout", {
        method: "POST",
        body: JSON.stringify(refreshToken ? { refresh_token: refreshToken } : {}),
      });
    } catch {
      // ignore errors during logout
    } finally {
      clearAuthSession();
      router.push("/login");
    }
  }

  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
        <div className="flex items-center gap-6">
          <Link href={user ? "/dashboard" : "/"} className="text-lg font-bold text-indigo-600">
            CareerPilot AI
          </Link>
          <nav className="flex items-center gap-4 text-sm font-medium text-slate-600">
            <Link href="/jobs" className="hover:text-indigo-600">
              Jobs
            </Link>
            {user && (
              <>
                <Link href="/dashboard" className="hover:text-indigo-600">
                  Dashboard
                </Link>
                <Link href="/profile" className="hover:text-indigo-600">
                  Candidate Profile
                </Link>
                <Link href="/resumes" className="hover:text-indigo-600">
                  Resumes
                </Link>
                <Link href="/applications" className="hover:text-indigo-600">
                  Applications CRM
                </Link>
                <Link href="/interviews" className="hover:text-indigo-600">
                  Mock Interviews
                </Link>
                <Link href="/outreach" className="hover:text-indigo-600">
                  Outreach
                </Link>
                <Link href="/analytics" className="hover:text-indigo-600">
                  Analytics
                </Link>
                <Link href="/notifications" className="hover:text-indigo-600">
                  Notifications
                </Link>
                <Link href="/orchestration" className="hover:text-indigo-600">
                  Orchestrator
                </Link>
                {user.role === "platform_admin" && (
                  <Link href="/admin" className="hover:text-indigo-600">
                    Admin Console
                  </Link>
                )}
              </>
            )}
          </nav>
        </div>

        <div className="flex items-center gap-3">
          {user ? (
            <>
              <span className="hidden text-sm text-slate-600 sm:inline">{user.email}</span>
              <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-medium text-indigo-700">
                {user.role === "platform_admin" ? "Platform Administrator" : "Candidate"}
              </span>
              <button
                onClick={handleLogout}
                className="rounded-md border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Sign out
              </button>
            </>
          ) : (
            <div className="flex items-center gap-2">
              <Link
                href="/login"
                className="rounded-md px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-100"
              >
                Sign in
              </Link>
              <Link
                href="/register"
                className="rounded-md bg-indigo-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-indigo-700"
              >
                Register
              </Link>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
