"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Navbar } from "@/components/Navbar";
import {
  apiFetch,
  clearAuthSession,
  getAccessToken,
  GmailConnectUrlResponse,
  GmailStatus,
  JobPosting,
  JobSearchResponse,
  LinkedInOutreachDraft,
  OutreachEmailDraft,
  RecruiterContact,
  TailoredResume,
  UserInfo,
} from "@/lib/api";

function OutreachAssistantContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const oauthCode = searchParams.get("code");

  const [user, setUser] = useState<UserInfo | null>(null);
  const [jobs, setJobs] = useState<JobPosting[]>([]);
  const [tailoredResumes, setTailoredResumes] = useState<TailoredResume[]>([]);
  const [recruiters, setRecruiters] = useState<RecruiterContact[]>([]);
  const [gmailStatus, setGmailStatus] = useState<GmailStatus>({ connected: false, email: null, scopes: [], connected_at: null });
  const [emailDrafts, setEmailDrafts] = useState<OutreachEmailDraft[]>([]);
  const [linkedinDrafts, setLinkedinDrafts] = useState<LinkedInOutreachDraft[]>([]);

  const [selectedJobId, setSelectedJobId] = useState<string>("");
  const [companyQuery, setCompanyQuery] = useState<string>("");
  const [selectedRecruiterId, setSelectedRecruiterId] = useState<string>("");
  const [selectedResumeId, setSelectedResumeId] = useState<string>("");
  const [attachmentFormat, setAttachmentFormat] = useState<"pdf" | "docx">("pdf");

  const [activeEmailDraft, setActiveEmailDraft] = useState<OutreachEmailDraft | null>(null);
  const [editSubject, setEditSubject] = useState("");
  const [editBody, setEditBody] = useState("");
  const [editRecipientEmail, setEditRecipientEmail] = useState("");

  const [copiedId, setCopiedId] = useState<string | null>(null);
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
      apiFetch<RecruiterContact[]>("/api/v1/outreach/recruiters"),
      apiFetch<GmailStatus>("/api/v1/outreach/gmail/status"),
      apiFetch<OutreachEmailDraft[]>("/api/v1/outreach/emails"),
      apiFetch<LinkedInOutreachDraft[]>("/api/v1/outreach/linkedin"),
    ])
      .then(([me, jobRes, resumes, recList, gmail, emails, linkedin]) => {
        setUser(me);
        setJobs(jobRes.items);
        setTailoredResumes(resumes);
        setRecruiters(recList);
        setGmailStatus(gmail);
        setEmailDrafts(emails);
        setLinkedinDrafts(linkedin);

        if (jobRes.items.length > 0) {
          setSelectedJobId(jobRes.items[0].id);
        }
        if (resumes.length > 0) {
          setSelectedResumeId(resumes[0].id);
        }
        if (recList.length > 0) {
          setSelectedRecruiterId(recList[0].id);
        }
        if (emails.length > 0) {
          setActiveEmailDraft(emails[0]);
          setEditSubject(emails[0].subject);
          setEditBody(emails[0].body_text);
          setEditRecipientEmail(emails[0].recipient_email);
        }
      })
      .catch(() => {
        clearAuthSession();
        router.replace("/login");
      })
      .finally(() => setLoading(false));
  }, [router]);

  useEffect(() => {
    if (!oauthCode || !getAccessToken()) return;
    setBusy(true);
    apiFetch<GmailStatus>("/api/v1/outreach/gmail/connect", {
      method: "POST",
      body: JSON.stringify({ code: oauthCode }),
    })
      .then((status) => {
        setGmailStatus(status);
        setStatusMsg(`Connected Gmail account: ${status.email}`);
        router.replace("/outreach");
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : "Failed to connect Gmail OAuth");
      })
      .finally(() => setBusy(false));
  }, [oauthCode, router]);

  async function handleDiscoverRecruiters() {
    setBusy(true);
    setError(null);
    setStatusMsg(null);
    try {
      const payload = companyQuery.trim()
        ? { company: companyQuery.trim() }
        : { job_posting_id: selectedJobId || undefined };
      const discovered = await apiFetch<RecruiterContact[]>(
        "/api/v1/outreach/recruiters/discover",
        {
          method: "POST",
          body: JSON.stringify(payload),
        }
      );
      setRecruiters((prev) => {
        const map = new Map<string, RecruiterContact>();
        for (const r of [...discovered, ...prev]) {
          map.set(r.id, r);
        }
        return Array.from(map.values());
      });
      if (discovered.length > 0) {
        setSelectedRecruiterId(discovered[0].id);
      }
      setStatusMsg(`Discovered ${discovered.length} verified recruiter contact(s).`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Recruiter discovery failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleConnectGmail() {
    setBusy(true);
    setError(null);
    try {
      const redirectUri = `${window.location.origin}/outreach`;
      const res = await apiFetch<GmailConnectUrlResponse>(
        `/api/v1/outreach/gmail/connect-url?redirect_uri=${encodeURIComponent(redirectUri)}`
      );
      if (!res.configured) {
        setError(
          "Google OAuth client credentials (GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET) are not configured on this server."
        );
        return;
      }
      window.location.href = res.authorization_url;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to initialize Gmail OAuth");
    } finally {
      setBusy(false);
    }
  }

  async function handleDisconnectGmail() {
    setBusy(true);
    setError(null);
    try {
      const res = await apiFetch<GmailStatus>("/api/v1/outreach/gmail/disconnect", {
        method: "DELETE",
      });
      setGmailStatus(res);
      setStatusMsg("Disconnected Gmail account.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to disconnect Gmail");
    } finally {
      setBusy(false);
    }
  }

  async function handleCreateEmailDraft(recruiterIdOverride?: string) {
    const recId = recruiterIdOverride || selectedRecruiterId;
    if (!recId) {
      setError("Please select or discover a verified recruiter first.");
      return;
    }
    setBusy(true);
    setError(null);
    setStatusMsg(null);
    try {
      const draft = await apiFetch<OutreachEmailDraft>("/api/v1/outreach/emails/draft", {
        method: "POST",
        body: JSON.stringify({
          recruiter_id: recId,
          job_posting_id: selectedJobId || null,
          tailored_resume_id: selectedResumeId || null,
          attachment_format: attachmentFormat,
        }),
      });
      setEmailDrafts((prev) => [draft, ...prev]);
      setActiveEmailDraft(draft);
      setEditSubject(draft.subject);
      setEditBody(draft.body_text);
      setEditRecipientEmail(draft.recipient_email);
      setStatusMsg("Outreach email draft created. Review and explicitly approve before sending.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create email draft");
    } finally {
      setBusy(false);
    }
  }

  async function handleSaveDraftEdits() {
    if (!activeEmailDraft) return;
    setBusy(true);
    setError(null);
    try {
      const updated = await apiFetch<OutreachEmailDraft>(
        `/api/v1/outreach/emails/${activeEmailDraft.id}`,
        {
          method: "PATCH",
          body: JSON.stringify({
            recipient_email: editRecipientEmail,
            subject: editSubject,
            body_text: editBody,
            tailored_resume_id: selectedResumeId || null,
            attachment_format: attachmentFormat,
          }),
        }
      );
      setActiveEmailDraft(updated);
      setEmailDrafts((prev) => prev.map((d) => (d.id === updated.id ? updated : d)));
      setStatusMsg("Draft changes saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update draft");
    } finally {
      setBusy(false);
    }
  }

  async function handleApproveAndSend() {
    if (!activeEmailDraft) return;
    setBusy(true);
    setError(null);
    setStatusMsg(null);
    try {
      const sent = await apiFetch<OutreachEmailDraft>(
        `/api/v1/outreach/emails/${activeEmailDraft.id}/approve`,
        {
          method: "POST",
          body: JSON.stringify({ approved: true }),
        }
      );
      setActiveEmailDraft(sent);
      setEmailDrafts((prev) => prev.map((d) => (d.id === sent.id ? sent : d)));
      setStatusMsg(`Approved & dispatched via Gmail (Message ID: ${sent.gmail_message_id}).`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to approve and send email");
    } finally {
      setBusy(false);
    }
  }

  async function handleGenerateLinkedIn(recruiterIdOverride?: string) {
    const recId = recruiterIdOverride || selectedRecruiterId;
    if (!recId) {
      setError("Please select or discover a verified recruiter first.");
      return;
    }
    setBusy(true);
    setError(null);
    setStatusMsg(null);
    try {
      const draft = await apiFetch<LinkedInOutreachDraft>("/api/v1/outreach/linkedin/generate", {
        method: "POST",
        body: JSON.stringify({
          recruiter_id: recId,
          job_posting_id: selectedJobId || null,
        }),
      });
      setLinkedinDrafts((prev) => [draft, ...prev]);
      setStatusMsg("Generated character-limit-compliant LinkedIn connection & follow-up drafts.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate LinkedIn messages");
    } finally {
      setBusy(false);
    }
  }

  async function handleCopyText(draftId: string, key: string, text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(key);
      setTimeout(() => setCopiedId(null), 2000);
      await apiFetch(`/api/v1/outreach/linkedin/${draftId}/copied`, { method: "POST" });
    } catch {
      setError("Could not copy to clipboard.");
    }
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-50">
        <Navbar user={user} />
        <main className="mx-auto max-w-6xl px-4 py-8 text-sm text-slate-500">
          Loading Recruiter Intelligence & Outreach Assistant...
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar user={user} />

      <main className="mx-auto max-w-6xl space-y-6 px-4 py-8">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">
              Recruiter Intelligence & Outreach Assistant
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Discover verified recruiters from authorized directories, draft approval-gated Gmail
              outreach with tailored resumes, and generate compliant LinkedIn messages.
            </p>
          </div>

          <div className="rounded-lg border border-slate-200 bg-white px-4 py-3 text-sm shadow-sm">
            <div className="flex items-center gap-3">
              <span
                className={`inline-block h-2.5 w-2.5 rounded-full ${
                  gmailStatus.connected ? "bg-emerald-500" : "bg-amber-400"
                }`}
              />
              <div>
                <p className="font-medium text-slate-900">
                  {gmailStatus.connected
                    ? `Gmail Connected: ${gmailStatus.email}`
                    : "Gmail Not Connected"}
                </p>
                <p className="text-xs text-slate-500">
                  Emails remain in draft until you explicitly approve sending.
                </p>
              </div>
              {gmailStatus.connected ? (
                <button
                  type="button"
                  onClick={handleDisconnectGmail}
                  disabled={busy}
                  className="rounded-md border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  Disconnect
                </button>
              ) : (
                <button
                  type="button"
                  onClick={handleConnectGmail}
                  disabled={busy}
                  className="rounded-md bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700"
                >
                  Connect Gmail OAuth
                </button>
              )}
            </div>
          </div>
        </div>

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        )}
        {statusMsg && (
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">
            {statusMsg}
          </div>
        )}

        {/* Section 1: Verified Recruiter Discovery */}
        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-lg font-semibold text-slate-900">
            1. Verified Recruiter & Hiring Contact Discovery
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Queries authorized people-data directories and official company pages only.
          </p>

          <div className="mt-4 grid gap-3 md:grid-cols-3">
            <div>
              <label className="block text-xs font-medium text-slate-700">Target Job</label>
              <select
                value={selectedJobId}
                onChange={(e) => setSelectedJobId(e.target.value)}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
              >
                {jobs.map((job) => (
                  <option key={job.id} value={job.id}>
                    {job.job_title} — {job.company}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">
                Or Target Company Name
              </label>
              <input
                type="text"
                value={companyQuery}
                onChange={(e) => setCompanyQuery(e.target.value)}
                placeholder="e.g., NovaPay, CloudScale"
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div className="flex items-end">
              <button
                type="button"
                onClick={handleDiscoverRecruiters}
                disabled={busy}
                className="w-full rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                Discover Verified Recruiters
              </button>
            </div>
          </div>

          <div className="mt-5 grid gap-3 md:grid-cols-2">
            {recruiters.map((rec) => {
              const isSelected = rec.id === selectedRecruiterId;
              return (
                <div
                  key={rec.id}
                  onClick={() => setSelectedRecruiterId(rec.id)}
                  className={`cursor-pointer rounded-lg border p-4 transition ${
                    isSelected
                      ? "border-indigo-500 bg-indigo-50/40"
                      : "border-slate-200 hover:border-slate-300"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h3 className="font-semibold text-slate-900">{rec.full_name}</h3>
                      <p className="text-xs text-slate-600">
                        {rec.designation} · {rec.department} ·{" "}
                        <span className="font-medium">{rec.company}</span>
                      </p>
                    </div>
                    <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
                      {rec.is_verified ? "Verified" : "Pending"}
                    </span>
                  </div>

                  <div className="mt-2 space-y-1 text-xs text-slate-600">
                    {rec.public_email && <p>Email: {rec.public_email}</p>}
                    <p>
                      Source: <span className="font-mono">{rec.source_directory}</span> ·{" "}
                      <a
                        href={rec.profile_url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-indigo-600 underline"
                      >
                        Public Profile
                      </a>
                    </p>
                  </div>

                  <div className="mt-3 flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        setSelectedRecruiterId(rec.id);
                        handleCreateEmailDraft(rec.id);
                      }}
                      disabled={busy}
                      className="rounded border border-indigo-600 px-2.5 py-1 text-xs font-medium text-indigo-600 hover:bg-indigo-50"
                    >
                      Draft Gmail Outreach
                    </button>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        setSelectedRecruiterId(rec.id);
                        handleGenerateLinkedIn(rec.id);
                      }}
                      disabled={busy}
                      className="rounded border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      Generate LinkedIn Messages
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        </section>

        {/* Section 2 & 3 Grid */}
        <div className="grid gap-6 lg:grid-cols-2">
          {/* Section 2: Approval-Gated Gmail Outreach */}
          <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-lg font-semibold text-slate-900">
              2. Gmail Outreach Drafts (Approval-Gated)
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Attach a tailored resume and review carefully. Nothing is sent until you click Approve.
            </p>

            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-slate-700">
                  Attach Tailored Resume
                </label>
                <select
                  value={selectedResumeId}
                  onChange={(e) => setSelectedResumeId(e.target.value)}
                  className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-xs"
                >
                  <option value="">No attachment</option>
                  {tailoredResumes.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.template_id} ({new Date(r.created_at).toLocaleDateString()})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">Format</label>
                <select
                  value={attachmentFormat}
                  onChange={(e) => setAttachmentFormat(e.target.value as "pdf" | "docx")}
                  className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-xs"
                >
                  <option value="pdf">PDF</option>
                  <option value="docx">DOCX</option>
                </select>
              </div>
            </div>

            <button
              type="button"
              onClick={() => handleCreateEmailDraft()}
              disabled={busy}
              className="mt-3 rounded-md bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
            >
              Create New Email Draft
            </button>

            {activeEmailDraft && (
              <div className="mt-4 space-y-3 rounded-lg border border-slate-200 bg-slate-50 p-4">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                      Active Draft
                    </span>
                    {activeEmailDraft.is_follow_up && (
                      <span className="rounded-full bg-purple-100 px-2 py-0.5 text-[11px] font-medium text-purple-800">
                        Follow-Up Draft
                      </span>
                    )}
                  </div>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                      activeEmailDraft.status === "approved_sent"
                        ? "bg-emerald-100 text-emerald-800"
                        : "bg-amber-100 text-amber-800"
                    }`}
                  >
                    {activeEmailDraft.status === "approved_sent"
                      ? "Approved & Sent"
                      : "Draft (Pending Approval)"}
                  </span>
                </div>

                <div>
                  <label className="block text-xs font-medium text-slate-700">Recipient</label>
                  <input
                    type="email"
                    value={editRecipientEmail}
                    onChange={(e) => setEditRecipientEmail(e.target.value)}
                    disabled={activeEmailDraft.status !== "draft"}
                    className="mt-1 w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700">Subject</label>
                  <input
                    type="text"
                    value={editSubject}
                    onChange={(e) => setEditSubject(e.target.value)}
                    disabled={activeEmailDraft.status !== "draft"}
                    className="mt-1 w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700">Body</label>
                  <textarea
                    rows={6}
                    value={editBody}
                    onChange={(e) => setEditBody(e.target.value)}
                    disabled={activeEmailDraft.status !== "draft"}
                    className="mt-1 w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                  />
                </div>

                {activeEmailDraft.status === "draft" && (
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={handleSaveDraftEdits}
                      disabled={busy}
                      className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
                    >
                      Save Draft
                    </button>
                    <button
                      type="button"
                      onClick={handleApproveAndSend}
                      disabled={busy || !gmailStatus.connected}
                      className="rounded-md bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
                    >
                      Approve & Send via Gmail
                    </button>
                  </div>
                )}
              </div>
            )}

            {emailDrafts.length > 0 && (
              <div className="mt-4 space-y-2">
                <p className="text-xs font-medium text-slate-700">Recent Email Drafts</p>
                {emailDrafts.slice(0, 5).map((d) => (
                  <button
                    key={d.id}
                    type="button"
                    onClick={() => {
                      setActiveEmailDraft(d);
                      setEditSubject(d.subject);
                      setEditBody(d.body_text);
                      setEditRecipientEmail(d.recipient_email);
                    }}
                    className="flex w-full items-center justify-between rounded border border-slate-200 px-3 py-2 text-left text-xs hover:bg-slate-50"
                  >
                    <span className="truncate font-medium text-slate-800">{d.subject}</span>
                    <span className="ml-2 shrink-0 text-slate-500">{d.status}</span>
                  </button>
                ))}
              </div>
            )}
          </section>

          {/* Section 3: LinkedIn Connection & Follow-Up Messages */}
          <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-lg font-semibold text-slate-900">
              3. LinkedIn Connection & Follow-Up Drafts
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Manual copy-and-send only — no automated LinkedIn actions are performed.
            </p>

            <button
              type="button"
              onClick={() => handleGenerateLinkedIn()}
              disabled={busy}
              className="mt-4 rounded-md bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              Generate LinkedIn Messages for Selected Recruiter
            </button>

            <div className="mt-4 space-y-4">
              {linkedinDrafts.length === 0 ? (
                <p className="text-xs text-slate-500">
                  No LinkedIn drafts generated yet. Select a recruiter and click generate.
                </p>
              ) : (
                linkedinDrafts.slice(0, 3).map((draft) => (
                  <div
                    key={draft.id}
                    className="space-y-3 rounded-lg border border-slate-200 bg-slate-50 p-4"
                  >
                    <div>
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-semibold text-slate-700">
                          Connection Request Note ({draft.connection_note_length} / 300 chars)
                        </span>
                        <button
                          type="button"
                          onClick={() =>
                            handleCopyText(
                              draft.id,
                              `note-${draft.id}`,
                              draft.connection_note
                            )
                          }
                          className="rounded border border-indigo-600 px-2.5 py-1 text-xs font-medium text-indigo-600 hover:bg-indigo-50"
                        >
                          {copiedId === `note-${draft.id}` ? "Copied!" : "Copy Connection Note"}
                        </button>
                      </div>
                      <p className="mt-1.5 rounded border border-slate-200 bg-white p-2.5 text-xs text-slate-800">
                        {draft.connection_note}
                      </p>
                    </div>

                    <div>
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-semibold text-slate-700">
                          Follow-Up Message ({draft.follow_up_length} / 1500 chars)
                        </span>
                        <button
                          type="button"
                          onClick={() =>
                            handleCopyText(
                              draft.id,
                              `followup-${draft.id}`,
                              draft.follow_up_message
                            )
                          }
                          className="rounded border border-indigo-600 px-2.5 py-1 text-xs font-medium text-indigo-600 hover:bg-indigo-50"
                        >
                          {copiedId === `followup-${draft.id}` ? "Copied!" : "Copy Follow-Up"}
                        </button>
                      </div>
                      <pre className="mt-1.5 whitespace-pre-wrap rounded border border-slate-200 bg-white p-2.5 font-sans text-xs text-slate-800">
                        {draft.follow_up_message}
                      </pre>
                    </div>
                  </div>
                ))
              )}
            </div>
          </section>
        </div>
      </main>
    </div>
  );
}

export default function OutreachPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-slate-50 p-8 text-sm text-slate-500">
          Loading Outreach Assistant...
        </div>
      }
    >
      <OutreachAssistantContent />
    </Suspense>
  );
}
