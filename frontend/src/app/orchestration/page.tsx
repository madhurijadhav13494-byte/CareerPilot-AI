"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Navbar } from "@/components/Navbar";
import { apiFetch, clearAuthSession, getAccessToken, UserInfo } from "@/lib/api";

interface WorkflowStep {
  step_name: string;
  agent_name: string;
  status: string;
  attempts: number;
  latency_ms: number;
  schema_validated: boolean;
}

interface WorkflowExecution {
  id: string;
  workflow_type: string;
  status: string;
  current_step: string | null;
  steps: WorkflowStep[];
  output_payload: Record<string, unknown> | null;
  retry_count: number;
  created_at: string;
}

interface ExternalActionExecution {
  id: string;
  approval_request_id: string;
  action_type: string;
  resource_type: string;
  status: string;
  executed_at: string;
}

interface ApprovalRequest {
  id: string;
  workflow_execution_id: string | null;
  action_type: string;
  resource_type: string;
  payload: Record<string, unknown>;
  payload_hash: string;
  status: string;
  decision_method: string | null;
  candidate_signature: string | null;
  created_at: string;
  external_execution: ExternalActionExecution | null;
}

interface AgentExecutionItem {
  id: string;
  agent_name: string;
  action_type: string;
  provider_name: string;
  model_name: string;
  status: string;
  total_tokens: number;
  latency_ms: number;
  estimated_cost_usd: number;
  created_at: string;
}

interface AgentExecutionSummary {
  total_executions: number;
  total_tokens: number;
  total_cost_usd: number;
  avg_latency_ms: number;
  items: AgentExecutionItem[];
}

export default function OrchestrationPage() {
  const router = useRouter();
  const [user, setUser] = useState<UserInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [workflowType, setWorkflowType] = useState("full_application_prep");
  const [workflows, setWorkflows] = useState<WorkflowExecution[]>([]);
  const [approvals, setApprovals] = useState<ApprovalRequest[]>([]);
  const [executions, setExecutions] = useState<AgentExecutionSummary | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  async function loadAll() {
    const [wf, ap, ex] = await Promise.all([
      apiFetch<WorkflowExecution[]>("/api/v1/orchestration/workflows"),
      apiFetch<ApprovalRequest[]>("/api/v1/orchestration/approvals"),
      apiFetch<AgentExecutionSummary>("/api/v1/orchestration/executions"),
    ]);
    setWorkflows(wf);
    setApprovals(ap);
    setExecutions(ex);
  }

  useEffect(() => {
    if (!getAccessToken()) {
      router.replace("/login");
      return;
    }

    apiFetch<UserInfo>("/api/v1/auth/me")
      .then(async (me) => {
        setUser(me);
        await loadAll();
      })
      .catch(() => {
        clearAuthSession();
        router.replace("/login");
      })
      .finally(() => setLoading(false));
  }, [router]);

  async function handleRunWorkflow() {
    setRunning(true);
    setMessage(null);
    try {
      const wf = await apiFetch<WorkflowExecution>("/api/v1/orchestration/workflows", {
        method: "POST",
        body: JSON.stringify({
          workflow_type: workflowType,
          prepare_approval_gate: true,
          external_action_type: "application_submission",
        }),
      });
      setMessage(`Workflow ${wf.workflow_type} status: ${wf.status}`);
      await loadAll();
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Failed to run workflow");
    } finally {
      setRunning(false);
    }
  }

  async function handleDecide(approvalId: string, approved: boolean) {
    setMessage(null);
    try {
      const updated = await apiFetch<ApprovalRequest>(
        `/api/v1/orchestration/approvals/${approvalId}/decide`,
        {
          method: "POST",
          body: JSON.stringify({
            approved,
            confirmation_text: approved ? "CONFIRM" : undefined,
            note: approved ? "Confirmed in Orchestrator UI" : "Rejected in Orchestrator UI",
          }),
        }
      );
      setMessage(
        approved
          ? `Approval confirmed and external action ${updated.external_execution?.status ?? "executed"}.`
          : "Approval request rejected; external action blocked."
      );
      await loadAll();
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Decision failed");
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-slate-600">
        Loading Career Orchestrator...
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar user={user} />
      <main className="mx-auto max-w-6xl space-y-6 px-4 py-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">
              Career Orchestrator &amp; Approval Gate
            </h1>
            <p className="text-sm text-slate-600">
              Multi-agent workflows with Pydantic schema validation, retries, and explicit candidate
              approval before external dispatch.
            </p>
          </div>
          <div className="flex items-center gap-3">
            <select
              value={workflowType}
              onChange={(e) => setWorkflowType(e.target.value)}
              className="rounded-md border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="full_application_prep">Full Application Prep + Gate</option>
              <option value="job_match_and_tailor">Job Match + Resume Tailor</option>
            </select>
            <button
              onClick={handleRunWorkflow}
              disabled={running}
              className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {running ? "Orchestrating..." : "Run Career Workflow"}
            </button>
          </div>
        </div>

        {message && (
          <div className="rounded-lg border border-indigo-200 bg-indigo-50 px-4 py-3 text-sm text-indigo-800">
            {message}
          </div>
        )}

        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-lg font-semibold text-slate-900">
            Mandatory Approval Gates ({approvals.length})
          </h2>
          {approvals.length === 0 ? (
            <p className="mt-2 text-sm text-slate-500">
              No approval requests yet. Run a workflow to prepare an approval-gated external action.
            </p>
          ) : (
            <div className="mt-4 space-y-3">
              {approvals.map((ap) => (
                <div
                  key={ap.id}
                  className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-slate-200 p-4"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-slate-900">{ap.action_type}</span>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                          ap.status === "approved"
                            ? "bg-emerald-100 text-emerald-800"
                            : ap.status === "rejected"
                              ? "bg-red-100 text-red-800"
                              : "bg-amber-100 text-amber-800"
                        }`}
                      >
                        {ap.status}
                      </span>
                    </div>
                    <p className="mt-1 font-mono text-xs text-slate-500">
                      Hash: {ap.payload_hash.slice(0, 18)}...
                    </p>
                    {ap.external_execution && (
                      <p className="mt-1 text-xs font-medium text-emerald-700">
                        External Action Dispatched ({ap.external_execution.status})
                      </p>
                    )}
                  </div>
                  {ap.status === "pending" && (
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => handleDecide(ap.id, true)}
                        className="rounded-md bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700"
                      >
                        Approve &amp; Dispatch
                      </button>
                      <button
                        onClick={() => handleDecide(ap.id, false)}
                        className="rounded-md border border-red-300 px-3 py-1.5 text-sm font-medium text-red-700 hover:bg-red-50"
                      >
                        Reject
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-lg font-semibold text-slate-900">
            Workflow Executions ({workflows.length})
          </h2>
          {workflows.length === 0 ? (
            <p className="mt-2 text-sm text-slate-500">No workflows executed yet.</p>
          ) : (
            <div className="mt-4 space-y-3">
              {workflows.map((wf) => (
                <div key={wf.id} className="rounded-lg border border-slate-200 p-4">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-900">{wf.workflow_type}</span>
                    <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                      {wf.status}
                    </span>
                  </div>
                  <div className="mt-2 flex flex-wrap gap-2">
                    {wf.steps.map((s) => (
                      <span
                        key={s.step_name}
                        className="rounded bg-indigo-50 px-2 py-1 text-xs text-indigo-700"
                      >
                        {s.step_name} ({s.status}, {s.latency_ms}ms)
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        {executions && (
          <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-lg font-semibold text-slate-900">Agent Token &amp; Cost Usage</h2>
            <div className="mt-3 grid grid-cols-2 gap-4 sm:grid-cols-4">
              <div className="rounded-lg bg-slate-50 p-3">
                <div className="text-xs text-slate-500">Executions</div>
                <div className="text-lg font-bold text-slate-900">
                  {executions.total_executions}
                </div>
              </div>
              <div className="rounded-lg bg-slate-50 p-3">
                <div className="text-xs text-slate-500">Total Tokens</div>
                <div className="text-lg font-bold text-slate-900">{executions.total_tokens}</div>
              </div>
              <div className="rounded-lg bg-slate-50 p-3">
                <div className="text-xs text-slate-500">Estimated Cost</div>
                <div className="text-lg font-bold text-slate-900">
                  ${executions.total_cost_usd.toFixed(4)}
                </div>
              </div>
              <div className="rounded-lg bg-slate-50 p-3">
                <div className="text-xs text-slate-500">Avg Latency</div>
                <div className="text-lg font-bold text-slate-900">
                  {executions.avg_latency_ms} ms
                </div>
              </div>
            </div>
          </section>
        )}
      </main>
    </div>
  );
}
