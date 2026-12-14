"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { Navbar } from "@/components/Navbar";
import {
  apiFetch,
  clearAuthSession,
  getAccessToken,
  InterviewDomain,
  InterviewMode,
  JobPosting,
  MockInterviewHistoryResponse,
  MockInterviewSession,
  UserInfo,
} from "@/lib/api";

const INTERVIEW_DOMAINS: InterviewDomain[] = [
  "Python",
  "Java",
  "DSA",
  "ML",
  "System Design",
  "Data Engineering",
  "Behavioral",
];

interface SpeechRecognitionInstance {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

export default function InterviewsPage() {
  const router = useRouter();
  const [user, setUser] = useState<UserInfo | null>(null);
  const [jobs, setJobs] = useState<JobPosting[]>([]);
  const [history, setHistory] = useState<MockInterviewHistoryResponse | null>(null);
  const [activeSession, setActiveSession] = useState<MockInterviewSession | null>(null);

  // Launcher form state
  const [selectedDomain, setSelectedDomain] = useState<InterviewDomain>("Python");
  const [selectedJobId, setSelectedJobId] = useState<string>("");
  const [inputMode, setInputMode] = useState<InterviewMode>("text");
  const [questionCount, setQuestionCount] = useState<number>(3);
  const [difficulty, setDifficulty] = useState<string>("auto");
  const [domainFilter, setDomainFilter] = useState<string>("all");

  // Answer state keyed by question.id
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [recordingQuestionId, setRecordingQuestionId] = useState<string | null>(null);
  const recognitionRef = useRef<SpeechRecognitionInstance | null>(null);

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
      apiFetch<MockInterviewHistoryResponse>("/api/v1/interviews/sessions"),
      apiFetch<{ items: JobPosting[] }>("/api/v1/jobs?limit=25"),
    ])
      .then(([me, hist, jobsData]) => {
        setUser(me);
        setHistory(hist);
        setJobs(jobsData.items || []);
        if (hist.items.length > 0) {
          setActiveSession(hist.items[0]);
          const initialAnswers: Record<string, string> = {};
          for (const resp of hist.items[0].responses || []) {
            initialAnswers[resp.question_id] = resp.answer_text;
          }
          setAnswers(initialAnswers);
        }
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : "Failed to load mock interviews");
        clearAuthSession();
        router.replace("/login");
      })
      .finally(() => setLoading(false));
  }, [router]);

  async function refreshHistory(filterDomain: string = domainFilter) {
    const query =
      filterDomain !== "all" ? `?domain=${encodeURIComponent(filterDomain)}` : "";
    const hist = await apiFetch<MockInterviewHistoryResponse>(
      `/api/v1/interviews/sessions${query}`
    );
    setHistory(hist);
  }

  async function handleStartSession() {
    setBusy(true);
    setError(null);
    setStatusMsg(null);
    try {
      const payload: Record<string, unknown> = {
        domain: selectedDomain,
        input_mode: inputMode,
        question_count: questionCount,
      };
      if (selectedJobId) {
        payload.job_posting_id = selectedJobId;
      }
      if (difficulty !== "auto") {
        payload.difficulty = difficulty;
      }

      const session = await apiFetch<MockInterviewSession>("/api/v1/interviews/sessions", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setActiveSession(session);
      setAnswers({});
      setStatusMsg(
        `Started ${session.domain} mock interview (${session.input_mode} mode, ${session.questions.length} questions).`
      );
      await refreshHistory();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start mock interview");
    } finally {
      setBusy(false);
    }
  }

  function toggleVoiceDictation(questionId: string) {
    if (recordingQuestionId === questionId) {
      recognitionRef.current?.stop();
      setRecordingQuestionId(null);
      return;
    }

    const win = window as unknown as {
      SpeechRecognition?: new () => SpeechRecognitionInstance;
      webkitSpeechRecognition?: new () => SpeechRecognitionInstance;
    };
    const SpeechRec = win.SpeechRecognition || win.webkitSpeechRecognition;
    if (!SpeechRec) {
      setStatusMsg(
        "Browser voice recognition is unavailable in this environment; you can type or paste your voice transcript below."
      );
      return;
    }

    try {
      const recognition = new SpeechRec();
      recognition.continuous = false;
      recognition.interimResults = false;
      recognition.lang = "en-US";
      recognition.onresult = (event) => {
        const transcript = Array.from(event.results)
          .map((res) => res[0]?.transcript || "")
          .join(" ")
          .trim();
        if (transcript) {
          setAnswers((prev) => ({
            ...prev,
            [questionId]: prev[questionId] ? `${prev[questionId]} ${transcript}` : transcript,
          }));
        }
      };
      recognition.onerror = () => {
        setRecordingQuestionId(null);
      };
      recognition.onend = () => {
        setRecordingQuestionId(null);
      };
      recognitionRef.current = recognition;
      setRecordingQuestionId(questionId);
      recognition.start();
    } catch {
      setRecordingQuestionId(null);
      setStatusMsg("Could not start microphone capture; please enter your response as text.");
    }
  }

  async function handleSubmitSession() {
    if (!activeSession) return;
    const responses = activeSession.questions
      .map((q) => ({
        question_id: q.id,
        answer_text: (answers[q.id] || "").trim(),
        input_mode: activeSession.input_mode === "voice" ? "voice" : "text",
        transcript_confidence: activeSession.input_mode === "voice" ? 0.92 : null,
      }))
      .filter((r) => r.answer_text.length > 0);

    if (responses.length === 0) {
      setError("Please provide at least one interview response before submitting.");
      return;
    }

    setBusy(true);
    setError(null);
    setStatusMsg(null);
    try {
      const evaluated = await apiFetch<MockInterviewSession>(
        `/api/v1/interviews/sessions/${activeSession.id}/submit`,
        {
          method: "POST",
          body: JSON.stringify({ responses }),
        }
      );
      setActiveSession(evaluated);
      setStatusMsg(
        `Evaluation complete! Overall Score: ${evaluated.overall_score ?? 0}/100.`
      );
      await refreshHistory();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit interview responses");
    } finally {
      setBusy(false);
    }
  }

  function handleSelectSession(session: MockInterviewSession) {
    setActiveSession(session);
    const loadedAnswers: Record<string, string> = {};
    for (const resp of session.responses || []) {
      loadedAnswers[resp.question_id] = resp.answer_text;
    }
    setAnswers(loadedAnswers);
    setError(null);
    setStatusMsg(null);
  }

  async function handleDomainFilterChange(nextFilter: string) {
    setDomainFilter(nextFilter);
    await refreshHistory(nextFilter);
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar user={user} />

      <main className="mx-auto max-w-6xl space-y-6 px-4 py-8">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">
              AI Mock Interview Studio & Performance Log
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Practice domain-specific and job-tailored interviews via text or voice, and track
              your evaluation scores over time.
            </p>
          </div>
          {history && (
            <div className="flex items-center gap-3">
              <div className="rounded-lg border border-slate-200 bg-white px-4 py-2 text-center shadow-sm">
                <div className="text-xs font-medium text-slate-500">Completed</div>
                <div className="text-lg font-bold text-slate-900">{history.completed_count}</div>
              </div>
              <div className="rounded-lg border border-slate-200 bg-white px-4 py-2 text-center shadow-sm">
                <div className="text-xs font-medium text-slate-500">Avg Score</div>
                <div className="text-lg font-bold text-indigo-600">
                  {history.average_score !== null ? `${history.average_score}/100` : "—"}
                </div>
              </div>
            </div>
          )}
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

        {/* Session Launcher */}
        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-lg font-semibold text-slate-900">Start New Mock Interview</h2>
          <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-5">
            <div>
              <label
                htmlFor="interview-domain"
                className="block text-xs font-medium text-slate-700"
              >
                Interview Domain
              </label>
              <select
                id="interview-domain"
                value={selectedDomain}
                onChange={(e) => setSelectedDomain(e.target.value as InterviewDomain)}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-900"
              >
                {INTERVIEW_DOMAINS.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>
            </div>

            <div className="md:col-span-2">
              <label htmlFor="target-job" className="block text-xs font-medium text-slate-700">
                Target Job (Optional)
              </label>
              <select
                id="target-job"
                value={selectedJobId}
                onChange={(e) => setSelectedJobId(e.target.value)}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-900"
              >
                <option value="">General Domain Practice</option>
                {jobs.map((job) => (
                  <option key={job.id} value={job.id}>
                    {job.job_title} — {job.company}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="input-mode" className="block text-xs font-medium text-slate-700">
                Input Mode
              </label>
              <select
                id="input-mode"
                value={inputMode}
                onChange={(e) => setInputMode(e.target.value as InterviewMode)}
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-900"
              >
                <option value="text">Text</option>
                <option value="voice">Voice (Speech-to-Text)</option>
              </select>
            </div>

            <div>
              <label htmlFor="question-count" className="block text-xs font-medium text-slate-700">
                Questions & Level
              </label>
              <div className="mt-1 flex gap-2">
                <select
                  id="question-count"
                  aria-label="Question Count"
                  value={questionCount}
                  onChange={(e) => setQuestionCount(Number(e.target.value))}
                  className="w-1/2 rounded-md border border-slate-300 px-2 py-2 text-sm text-slate-900"
                >
                  <option value={3}>3 Qs</option>
                  <option value={4}>4 Qs</option>
                  <option value={5}>5 Qs</option>
                </select>
                <select
                  aria-label="Difficulty"
                  value={difficulty}
                  onChange={(e) => setDifficulty(e.target.value)}
                  className="w-1/2 rounded-md border border-slate-300 px-2 py-2 text-sm text-slate-900"
                >
                  <option value="auto">Auto</option>
                  <option value="entry">Entry</option>
                  <option value="mid">Mid</option>
                  <option value="senior">Senior</option>
                </select>
              </div>
            </div>
          </div>

          <div className="mt-4 flex justify-end">
            <button
              type="button"
              onClick={handleStartSession}
              disabled={busy || loading}
              className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {busy ? "Working..." : "Start Mock Interview"}
            </button>
          </div>
        </section>

        {/* Active Session / Evaluation */}
        {activeSession && (
          <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-full bg-indigo-50 px-3 py-0.5 text-xs font-semibold text-indigo-700">
                    {activeSession.domain}
                  </span>
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                    Mode: {activeSession.input_mode}
                  </span>
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                    Level: {activeSession.difficulty}
                  </span>
                  {activeSession.job_title && (
                    <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700">
                      Target: {activeSession.job_title} @ {activeSession.company}
                    </span>
                  )}
                </div>
                <p className="mt-2 text-xs text-slate-500">
                  Session ID: {activeSession.id}
                </p>
              </div>

              {activeSession.status === "completed" && activeSession.overall_score !== null && (
                <div className="rounded-lg border border-indigo-200 bg-indigo-50 px-4 py-2 text-center">
                  <div className="text-xs font-medium text-indigo-700">Overall Score</div>
                  <div className="text-2xl font-bold text-indigo-900">
                    {activeSession.overall_score} / 100
                  </div>
                </div>
              )}
            </div>

            {/* Evaluation Summary Banner */}
            {activeSession.status === "completed" && activeSession.feedback_summary && (
              <div className="mt-4 space-y-3 rounded-lg border border-slate-200 bg-slate-50 p-4">
                <div>
                  <h3 className="text-sm font-semibold text-slate-900">
                    Constructive Feedback Summary
                  </h3>
                  <p className="mt-1 text-sm text-slate-700">
                    {activeSession.feedback_summary}
                  </p>
                </div>
                {activeSession.improvement_suggestions &&
                  activeSession.improvement_suggestions.length > 0 && (
                    <div>
                      <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                        Improvement Suggestions
                      </h4>
                      <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-slate-700">
                        {activeSession.improvement_suggestions.map((item, idx) => (
                          <li key={idx}>{item}</li>
                        ))}
                      </ul>
                    </div>
                  )}
              </div>
            )}

            {/* Questions & Answers */}
            <div className="mt-6 space-y-5">
              {activeSession.questions.map((q) => {
                const qEval = activeSession.question_evaluations?.find(
                  (e) => e.question_id === q.id
                );
                const isCompleted = activeSession.status === "completed";
                return (
                  <div
                    key={q.id}
                    className="rounded-lg border border-slate-200 bg-white p-4"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs font-semibold uppercase tracking-wide text-indigo-600">
                        Question {q.order} — {q.topic}
                      </span>
                      {qEval && (
                        <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-700">
                          Score: {qEval.score}/100
                        </span>
                      )}
                    </div>
                    <p className="mt-2 text-sm font-medium text-slate-900">{q.prompt}</p>

                    {q.rubric_points.length > 0 && (
                      <div className="mt-2 text-xs text-slate-500">
                        Focus areas: {q.rubric_points.join(" • ")}
                      </div>
                    )}

                    <div className="mt-3">
                      <div className="flex items-center justify-between">
                        <label
                          htmlFor={`answer-${q.id}`}
                          className="text-xs font-medium text-slate-700"
                        >
                          {activeSession.input_mode === "voice"
                            ? "Voice Transcript / Response"
                            : "Your Response"}
                        </label>
                        {!isCompleted && activeSession.input_mode === "voice" && (
                          <button
                            type="button"
                            onClick={() => toggleVoiceDictation(q.id)}
                            className="rounded border border-indigo-300 bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-100"
                          >
                            {recordingQuestionId === q.id
                              ? "Stop Recording"
                              : "Record Voice Answer"}
                          </button>
                        )}
                      </div>
                      <textarea
                        id={`answer-${q.id}`}
                        rows={4}
                        disabled={isCompleted}
                        value={answers[q.id] || ""}
                        onChange={(e) =>
                          setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))
                        }
                        placeholder="Write or dictate a structured response covering key concepts, trade-offs, and examples..."
                        className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-900 disabled:bg-slate-50"
                      />
                    </div>

                    {qEval && (
                      <div className="mt-3 space-y-2 rounded-md border border-slate-100 bg-slate-50 p-3 text-xs">
                        {qEval.strengths.length > 0 && (
                          <div className="text-emerald-700">
                            <span className="font-semibold">Strengths:</span>{" "}
                            {qEval.strengths.join(" ")}
                          </div>
                        )}
                        {qEval.gaps.length > 0 && (
                          <div className="text-amber-700">
                            <span className="font-semibold">Knowledge Gaps:</span>{" "}
                            {qEval.gaps.join(" ")}
                          </div>
                        )}
                        <div className="text-slate-700">
                          <span className="font-semibold">Suggestion:</span> {qEval.suggestion}
                        </div>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>

            {activeSession.status !== "completed" && (
              <div className="mt-6 flex justify-end">
                <button
                  type="button"
                  onClick={handleSubmitSession}
                  disabled={busy}
                  className="rounded-md bg-emerald-600 px-5 py-2 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                >
                  {busy ? "Evaluating..." : "Submit & Evaluate Interview"}
                </button>
              </div>
            )}
          </section>
        )}

        {/* Historical Interview Performance Log */}
        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-lg font-semibold text-slate-900">
              Historical Interview Performance Log
            </h2>
            <select
              aria-label="Filter history by domain"
              value={domainFilter}
              onChange={(e) => handleDomainFilterChange(e.target.value)}
              className="rounded-md border border-slate-300 px-3 py-1.5 text-sm text-slate-900"
            >
              <option value="all">All Domains</option>
              {INTERVIEW_DOMAINS.map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>
          </div>

          {!history || history.items.length === 0 ? (
            <p className="mt-4 text-sm text-slate-500">
              No mock interview sessions recorded yet. Start your first session above!
            </p>
          ) : (
            <div className="mt-4 divide-y divide-slate-100">
              {history.items.map((item) => (
                <div
                  key={item.id}
                  className="flex flex-col justify-between gap-3 py-3 sm:flex-row sm:items-center"
                >
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold text-slate-900">{item.domain}</span>
                      <span className="rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-600">
                        {item.input_mode}
                      </span>
                      <span
                        className={`rounded px-2 py-0.5 text-xs font-medium ${
                          item.status === "completed"
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-amber-50 text-amber-700"
                        }`}
                      >
                        {item.status === "completed" ? "Completed" : "In Progress"}
                      </span>
                      {item.job_title && (
                        <span className="text-xs text-slate-600">
                          {item.job_title} @ {item.company}
                        </span>
                      )}
                    </div>
                    <div className="mt-1 text-xs text-slate-500">
                      Started {new Date(item.started_at).toLocaleString()}
                    </div>
                  </div>

                  <div className="flex items-center gap-4">
                    <div className="text-sm font-bold text-indigo-600">
                      {item.overall_score !== null ? `${item.overall_score}/100` : "Pending"}
                    </div>
                    <button
                      type="button"
                      onClick={() => handleSelectSession(item)}
                      className="rounded-md border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      {item.status === "completed" ? "View Report" : "Resume"}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
