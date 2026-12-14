"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Navbar } from "@/components/Navbar";
import {
  apiFetch,
  AutomationEvaluateResponse,
  AutomationPreferences,
  clearAuthSession,
  getAccessToken,
  NotificationItem,
  NotificationListResponse,
  UserInfo,
} from "@/lib/api";

const EVENT_TYPE_LABELS: Record<string, { label: string; classes: string }> = {
  job_match: {
    label: "High-Match Job",
    classes: "bg-emerald-50 text-emerald-700 border-emerald-200",
  },
  application_deadline: {
    label: "Deadline Reminder",
    classes: "bg-amber-50 text-amber-700 border-amber-200",
  },
  interview_reminder: {
    label: "Interview Reminder",
    classes: "bg-indigo-50 text-indigo-700 border-indigo-200",
  },
  follow_up_approval_required: {
    label: "Follow-Up Approval",
    classes: "bg-purple-50 text-purple-700 border-purple-200",
  },
};

export default function NotificationsPage() {
  const router = useRouter();
  const [user, setUser] = useState<UserInfo | null>(null);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [prefs, setPrefs] = useState<AutomationPreferences | null>(null);

  const [eventFilter, setEventFilter] = useState<string>("all");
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
      apiFetch<NotificationListResponse>("/api/v1/notifications"),
      apiFetch<AutomationPreferences>("/api/v1/notifications/preferences"),
    ])
      .then(([me, notifRes, prefRes]) => {
        setUser(me);
        setNotifications(notifRes.items);
        setUnreadCount(notifRes.unread_count);
        setPrefs(prefRes);
      })
      .catch(() => {
        clearAuthSession();
        router.replace("/login");
      })
      .finally(() => setLoading(false));
  }, [router]);

  async function refreshNotifications() {
    const res = await apiFetch<NotificationListResponse>("/api/v1/notifications");
    setNotifications(res.items);
    setUnreadCount(res.unread_count);
  }

  async function handleRunSweep() {
    setBusy(true);
    setError(null);
    setStatusMsg(null);
    try {
      const res = await apiFetch<AutomationEvaluateResponse>("/api/v1/notifications/evaluate", {
        method: "POST",
      });
      await refreshNotifications();
      setStatusMsg(
        `Automation check complete: ${res.total_notifications_created} new notification(s), ${res.follow_up_drafts_created} follow-up draft(s) generated.`
      );
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to run automation sweep");
    } finally {
      setBusy(false);
    }
  }

  async function handleMarkRead(id: string) {
    setError(null);
    try {
      await apiFetch<NotificationItem>(`/api/v1/notifications/${id}/read`, {
        method: "POST",
      });
      await refreshNotifications();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to mark notification read");
    }
  }

  async function handleMarkAllRead() {
    setBusy(true);
    setError(null);
    try {
      await apiFetch<{ marked_read: number }>("/api/v1/notifications/read-all", {
        method: "POST",
      });
      await refreshNotifications();
      setStatusMsg("All notifications marked as read.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to mark all notifications read");
    } finally {
      setBusy(false);
    }
  }

  async function handleSavePreferences(e: React.FormEvent) {
    e.preventDefault();
    if (!prefs) return;
    setBusy(true);
    setError(null);
    setStatusMsg(null);
    try {
      const updated = await apiFetch<AutomationPreferences>("/api/v1/notifications/preferences", {
        method: "PUT",
        body: JSON.stringify({
          in_app_enabled: prefs.in_app_enabled,
          email_enabled: prefs.email_enabled,
          job_match_min_score: prefs.job_match_min_score,
          deadline_reminder_hours: prefs.deadline_reminder_hours,
          interview_reminder_hours: prefs.interview_reminder_hours,
          follow_up_business_days: prefs.follow_up_business_days,
        }),
      });
      setPrefs(updated);
      setStatusMsg("Automation preferences saved.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to save preferences");
    } finally {
      setBusy(false);
    }
  }

  const visibleNotifications =
    eventFilter === "all"
      ? notifications
      : notifications.filter((n) => n.event_type === eventFilter);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-slate-600">
        Loading notifications & automation center...
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar user={user} />
      <main className="mx-auto max-w-6xl px-4 py-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">
              Notifications &amp; Event-Driven Automation
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Automated alerts for high-compatibility jobs, approaching deadlines, upcoming
              interviews, and approval-gated recruiter follow-up drafts.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={handleRunSweep}
              className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              Run Automation Check Now
            </button>
            <button
              type="button"
              disabled={busy || unreadCount === 0}
              onClick={handleMarkAllRead}
              className="rounded-md border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              Mark All Read ({unreadCount})
            </button>
          </div>
        </div>

        {error && (
          <div className="mt-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        )}
        {statusMsg && (
          <div className="mt-4 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">
            {statusMsg}
          </div>
        )}

        <div className="mt-6 grid gap-6 lg:grid-cols-3">
          {/* Left 2 columns: Notification Feed */}
          <section className="space-y-4 lg:col-span-2">
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="flex flex-wrap items-center gap-2">
                {[
                  { key: "all", label: "All" },
                  { key: "job_match", label: "Job Matches" },
                  { key: "application_deadline", label: "Deadlines" },
                  { key: "interview_reminder", label: "Interviews" },
                  { key: "follow_up_approval_required", label: "Follow-Ups" },
                ].map((tab) => (
                  <button
                    key={tab.key}
                    type="button"
                    onClick={() => setEventFilter(tab.key)}
                    className={`rounded-md px-3 py-1.5 text-xs font-medium ${
                      eventFilter === tab.key
                        ? "bg-indigo-600 text-white"
                        : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                    }`}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>
              <span className="text-xs text-slate-500">
                {visibleNotifications.length} notification(s)
              </span>
            </div>

            {visibleNotifications.length === 0 ? (
              <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 shadow-sm">
                No notifications yet. Click &ldquo;Run Automation Check Now&rdquo; to evaluate new
                job matches, deadlines, interviews, and follow-up drafts.
              </div>
            ) : (
              <div className="space-y-3">
                {visibleNotifications.map((item) => {
                  const badge = EVENT_TYPE_LABELS[item.event_type] ?? {
                    label: item.event_type,
                    classes: "bg-slate-100 text-slate-700 border-slate-200",
                  };
                  return (
                    <div
                      key={item.id}
                      className={`rounded-xl border p-4 shadow-sm transition ${
                        item.is_read
                          ? "border-slate-200 bg-white"
                          : "border-indigo-200 bg-indigo-50/40"
                      }`}
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <span
                            className={`rounded-full border px-2.5 py-0.5 text-xs font-medium ${badge.classes}`}
                          >
                            {badge.label}
                          </span>
                          {!item.is_read && (
                            <span className="rounded-full bg-indigo-600 px-2 py-0.5 text-[10px] font-semibold uppercase text-white">
                              Unread
                            </span>
                          )}
                          {item.email_sent && (
                            <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600">
                              Email Sent
                            </span>
                          )}
                        </div>
                        <span className="text-xs text-slate-400">
                          {new Date(item.created_at).toLocaleString()}
                        </span>
                      </div>

                      <h3 className="mt-2 text-sm font-semibold text-slate-900">{item.title}</h3>
                      <p className="mt-1 text-sm text-slate-600">{item.message}</p>

                      <div className="mt-3 flex flex-wrap items-center gap-3">
                        {!item.is_read && (
                          <button
                            type="button"
                            onClick={() => handleMarkRead(item.id)}
                            className="text-xs font-medium text-indigo-600 hover:underline"
                          >
                            Mark as Read
                          </button>
                        )}
                        {item.event_type === "follow_up_approval_required" && (
                          <Link
                            href="/outreach"
                            className="text-xs font-medium text-purple-700 hover:underline"
                          >
                            Review &amp; Approve Follow-Up Draft &rarr;
                          </Link>
                        )}
                        {item.event_type === "job_match" && (
                          <Link
                            href="/jobs"
                            className="text-xs font-medium text-emerald-700 hover:underline"
                          >
                            View Matched Jobs &rarr;
                          </Link>
                        )}
                        {(item.event_type === "application_deadline" ||
                          item.event_type === "interview_reminder") && (
                          <Link
                            href="/applications"
                            className="text-xs font-medium text-amber-700 hover:underline"
                          >
                            Open Applications CRM &rarr;
                          </Link>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </section>

          {/* Right column: Automation Preferences */}
          <aside className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm h-fit">
            <h2 className="text-base font-semibold text-slate-900">Automation Thresholds</h2>
            <p className="mt-1 text-xs text-slate-500">
              Configure when background workers trigger alerts and follow-up drafts.
            </p>

            {prefs && (
              <form onSubmit={handleSavePreferences} className="mt-4 space-y-4">
                <label className="flex items-center justify-between text-sm text-slate-700">
                  <span>In-App Notifications</span>
                  <input
                    type="checkbox"
                    checked={prefs.in_app_enabled}
                    onChange={(e) =>
                      setPrefs({ ...prefs, in_app_enabled: e.target.checked })
                    }
                    className="h-4 w-4 rounded border-slate-300 text-indigo-600"
                  />
                </label>

                <label className="flex items-center justify-between text-sm text-slate-700">
                  <span>Email Notifications</span>
                  <input
                    type="checkbox"
                    checked={prefs.email_enabled}
                    onChange={(e) =>
                      setPrefs({ ...prefs, email_enabled: e.target.checked })
                    }
                    className="h-4 w-4 rounded border-slate-300 text-indigo-600"
                  />
                </label>

                <div>
                  <label
                    htmlFor="job-match-min-score"
                    className="block text-xs font-medium text-slate-700"
                  >
                    High-Compatibility Job Threshold (%)
                  </label>
                  <input
                    id="job-match-min-score"
                    type="number"
                    min={0}
                    max={100}
                    value={prefs.job_match_min_score}
                    onChange={(e) =>
                      setPrefs({
                        ...prefs,
                        job_match_min_score: Number(e.target.value) || 0,
                      })
                    }
                    className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
                  />
                </div>

                <div>
                  <label
                    htmlFor="deadline-reminder-hours"
                    className="block text-xs font-medium text-slate-700"
                  >
                    Application Deadline Window (hours)
                  </label>
                  <input
                    id="deadline-reminder-hours"
                    type="number"
                    min={1}
                    max={336}
                    value={prefs.deadline_reminder_hours}
                    onChange={(e) =>
                      setPrefs({
                        ...prefs,
                        deadline_reminder_hours: Number(e.target.value) || 48,
                      })
                    }
                    className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
                  />
                </div>

                <div>
                  <label
                    htmlFor="interview-reminder-hours"
                    className="block text-xs font-medium text-slate-700"
                  >
                    Interview Reminder Window (hours)
                  </label>
                  <input
                    id="interview-reminder-hours"
                    type="number"
                    min={1}
                    max={168}
                    value={prefs.interview_reminder_hours}
                    onChange={(e) =>
                      setPrefs({
                        ...prefs,
                        interview_reminder_hours: Number(e.target.value) || 24,
                      })
                    }
                    className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
                  />
                </div>

                <div>
                  <label
                    htmlFor="follow-up-business-days"
                    className="block text-xs font-medium text-slate-700"
                  >
                    Follow-Up Non-Response Threshold (business days)
                  </label>
                  <input
                    id="follow-up-business-days"
                    type="number"
                    min={1}
                    max={30}
                    value={prefs.follow_up_business_days}
                    onChange={(e) =>
                      setPrefs({
                        ...prefs,
                        follow_up_business_days: Number(e.target.value) || 5,
                      })
                    }
                    className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm"
                  />
                </div>

                <button
                  type="submit"
                  disabled={busy}
                  className="w-full rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
                >
                  Save Preferences
                </button>
              </form>
            )}
          </aside>
        </div>
      </main>
    </div>
  );
}
