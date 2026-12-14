"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Navbar } from "@/components/Navbar";
import {
  ApiError,
  apiFetch,
  clearAuthSession,
  getAccessToken,
  JobIngestionRun,
  JobIngestSummary,
  UserInfo,
} from "@/lib/api";

interface AIProvider {
  id: string;
  provider_name: string;
  model_name: string;
  is_enabled: boolean;
  is_default: boolean;
  priority: number;
}

interface JobProvider {
  id: string;
  provider_name: string;
  base_url: string;
  is_enabled: boolean;
  sync_interval_minutes: number;
}

interface SystemConfig {
  id: string;
  key: string;
  value: Record<string, unknown>;
  description: string | null;
}

interface AuditLogEntry {
  id: string;
  user_id: string | null;
  action: string;
  resource_type: string;
  created_at: string;
}

interface AgentExecutionItem {
  id: string;
  agent_name: string;
  action_type: string;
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

export default function AdminPage() {
  const router = useRouter();
  const [user, setUser] = useState<UserInfo | null>(null);
  const [forbidden, setForbidden] = useState(false);
  const [loading, setLoading] = useState(true);
  const [aiProviders, setAiProviders] = useState<AIProvider[]>([]);
  const [jobProviders, setJobProviders] = useState<JobProvider[]>([]);
  const [configs, setConfigs] = useState<SystemConfig[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);
  const [agentSummary, setAgentSummary] = useState<AgentExecutionSummary | null>(null);
  const [ingestionRuns, setIngestionRuns] = useState<JobIngestionRun[]>([]);
  const [ingesting, setIngesting] = useState(false);
  const [ingestMessage, setIngestMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!getAccessToken()) {
      router.replace("/login");
      return;
    }

    apiFetch<UserInfo>("/api/v1/auth/me")
      .then(async (me) => {
        setUser(me);
        try {
          const [ai, jobs, cfgs, logs, runs, agents] = await Promise.all([
            apiFetch<AIProvider[]>("/api/v1/admin/providers/ai"),
            apiFetch<JobProvider[]>("/api/v1/admin/providers/jobs"),
            apiFetch<SystemConfig[]>("/api/v1/admin/configs"),
            apiFetch<AuditLogEntry[]>("/api/v1/admin/audit-logs?limit=25"),
            apiFetch<JobIngestionRun[]>("/api/v1/admin/jobs/ingestion-runs?limit=15"),
            apiFetch<AgentExecutionSummary>("/api/v1/admin/agent-executions?limit=25"),
          ]);
          setAiProviders(ai);
          setJobProviders(jobs);
          setConfigs(cfgs);
          setAuditLogs(logs);
          setIngestionRuns(runs);
          setAgentSummary(agents);
        } catch (err) {
          if (err instanceof ApiError && err.status === 403) {
            setForbidden(true);
          } else {
            throw err;
          }
        }
      })
      .catch(() => {
        clearAuthSession();
        router.replace("/login");
      })
      .finally(() => setLoading(false));
  }, [router]);

  async function handleRunIngestion() {
    setIngesting(true);
    setIngestMessage(null);
    try {
      const summary = await apiFetch<JobIngestSummary>("/api/v1/admin/jobs/ingest", {
        method: "POST",
        body: JSON.stringify({}),
      });
      setIngestMessage(
        `Ingestion complete: ${summary.total_created} created, ${summary.total_deduplicated} deduplicated, ${summary.total_expired} expired.`
      );
      const runs = await apiFetch<JobIngestionRun[]>("/api/v1/admin/jobs/ingestion-runs?limit=15");
      setIngestionRuns(runs);
    } catch (err) {
      setIngestMessage(err instanceof Error ? err.message : "Ingestion failed");
    } finally {
      setIngesting(false);
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-slate-600">
        Loading admin console...
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar user={user} />
      <main className="mx-auto max-w-6xl px-4 py-8">
        <h1 className="text-2xl font-bold text-slate-900">Platform Administration</h1>

        {forbidden ? (
          <div
            role="alert"
            className="mt-6 rounded-xl border border-red-200 bg-red-50 p-6 text-red-800"
          >
            <h2 className="text-lg font-semibold">403 Forbidden — Access Denied</h2>
            <p className="mt-1 text-sm">
              Platform Administrator permissions are required to view or modify system
              configurations, providers, and audit logs.
            </p>
          </div>
        ) : (
          <div className="mt-6 space-y-6">
            <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
              <h2 className="text-lg font-semibold text-slate-900">AI Providers</h2>
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                    <tr>
                      <th className="py-2">Provider</th>
                      <th className="py-2">Model</th>
                      <th className="py-2">Priority</th>
                      <th className="py-2">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {aiProviders.map((p) => (
                      <tr key={p.id}>
                        <td className="py-2 font-medium">{p.provider_name}</td>
                        <td className="py-2">{p.model_name}</td>
                        <td className="py-2">{p.priority}</td>
                        <td className="py-2">{p.is_enabled ? "Enabled" : "Disabled"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {ingestionRuns.length > 0 && (
                <div className="mt-6">
                  <h3 className="text-sm font-semibold text-slate-700">Recent Ingestion Runs</h3>
                  <div className="mt-2 overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-slate-200 uppercase text-slate-500">
                        <tr>
                          <th className="py-1.5">Provider</th>
                          <th className="py-1.5">Status</th>
                          <th className="py-1.5">Fetched</th>
                          <th className="py-1.5">Created</th>
                          <th className="py-1.5">Deduplicated</th>
                          <th className="py-1.5">Expired</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {ingestionRuns.map((run) => (
                          <tr key={run.id}>
                            <td className="py-1.5 font-medium">{run.provider_name}</td>
                            <td className="py-1.5">{run.status}</td>
                            <td className="py-1.5">{run.fetched_count}</td>
                            <td className="py-1.5">{run.created_count}</td>
                            <td className="py-1.5">{run.deduplicated_count}</td>
                            <td className="py-1.5">{run.expired_count}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </section>

            <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="text-lg font-semibold text-slate-900">Job Data Providers</h2>
                <button
                  type="button"
                  onClick={handleRunIngestion}
                  disabled={ingesting}
                  className="rounded-md bg-indigo-600 px-3 py-1.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                >
                  {ingesting ? "Running Ingestion..." : "Run Job Ingestion"}
                </button>
              </div>
              {ingestMessage && (
                <p className="mt-2 rounded bg-indigo-50 px-3 py-2 text-xs font-medium text-indigo-800">
                  {ingestMessage}
                </p>
              )}
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                    <tr>
                      <th className="py-2">Provider</th>
                      <th className="py-2">Base URL</th>
                      <th className="py-2">Sync Interval</th>
                      <th className="py-2">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {jobProviders.map((j) => (
                      <tr key={j.id}>
                        <td className="py-2 font-medium">{j.provider_name}</td>
                        <td className="py-2 text-slate-600">{j.base_url}</td>
                        <td className="py-2">{j.sync_interval_minutes} min</td>
                        <td className="py-2">{j.is_enabled ? "Enabled" : "Disabled"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {ingestionRuns.length > 0 && (
                <div className="mt-6">
                  <h3 className="text-sm font-semibold text-slate-700">Recent Ingestion Runs</h3>
                  <div className="mt-2 overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-slate-200 uppercase text-slate-500">
                        <tr>
                          <th className="py-1.5">Provider</th>
                          <th className="py-1.5">Status</th>
                          <th className="py-1.5">Fetched</th>
                          <th className="py-1.5">Created</th>
                          <th className="py-1.5">Deduplicated</th>
                          <th className="py-1.5">Expired</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {ingestionRuns.map((run) => (
                          <tr key={run.id}>
                            <td className="py-1.5 font-medium">{run.provider_name}</td>
                            <td className="py-1.5">{run.status}</td>
                            <td className="py-1.5">{run.fetched_count}</td>
                            <td className="py-1.5">{run.created_count}</td>
                            <td className="py-1.5">{run.deduplicated_count}</td>
                            <td className="py-1.5">{run.expired_count}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </section>

            <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
              <h2 className="text-lg font-semibold text-slate-900">System Configurations</h2>
              <ul className="mt-3 divide-y divide-slate-100 text-sm">
                {configs.map((c) => (
                  <li key={c.id} className="py-2">
                    <span className="font-mono font-medium text-indigo-700">{c.key}</span>:{" "}
                    <span className="text-slate-600">{JSON.stringify(c.value)}</span>
                  </li>
                ))}
              </ul>
            </section>

            <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
              <h2 className="text-lg font-semibold text-slate-900">
                AI Agent Executions &amp; Cost Ledger
              </h2>
              {agentSummary && (
                <div className="mt-3 space-y-4">
                  <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
                    <div className="rounded-lg bg-slate-50 p-3">
                      <div className="text-xs text-slate-500">Executions</div>
                      <div className="text-lg font-bold">{agentSummary.total_executions}</div>
                    </div>
                    <div className="rounded-lg bg-slate-50 p-3">
                      <div className="text-xs text-slate-500">Total Tokens</div>
                      <div className="text-lg font-bold">{agentSummary.total_tokens}</div>
                    </div>
                    <div className="rounded-lg bg-slate-50 p-3">
                      <div className="text-xs text-slate-500">Estimated Cost</div>
                      <div className="text-lg font-bold">
                        ${agentSummary.total_cost_usd.toFixed(4)}
                      </div>
                    </div>
                    <div className="rounded-lg bg-slate-50 p-3">
                      <div className="text-xs text-slate-500">Avg Latency</div>
                      <div className="text-lg font-bold">{agentSummary.avg_latency_ms} ms</div>
                    </div>
                  </div>
                </div>
              )}
            </section>

            <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
              <h2 className="text-lg font-semibold text-slate-900">Recent Audit Logs</h2>
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                    <tr>
                      <th className="py-2">Action</th>
                      <th className="py-2">Resource</th>
                      <th className="py-2">Timestamp</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {auditLogs.map((log) => (
                      <tr key={log.id}>
                        <td className="py-2 font-mono text-xs">{log.action}</td>
                        <td className="py-2">{log.resource_type}</td>
                        <td className="py-2 text-slate-500">
                          {new Date(log.created_at).toLocaleString()}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {ingestionRuns.length > 0 && (
                <div className="mt-6">
                  <h3 className="text-sm font-semibold text-slate-700">Recent Ingestion Runs</h3>
                  <div className="mt-2 overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-slate-200 uppercase text-slate-500">
                        <tr>
                          <th className="py-1.5">Provider</th>
                          <th className="py-1.5">Status</th>
                          <th className="py-1.5">Fetched</th>
                          <th className="py-1.5">Created</th>
                          <th className="py-1.5">Deduplicated</th>
                          <th className="py-1.5">Expired</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {ingestionRuns.map((run) => (
                          <tr key={run.id}>
                            <td className="py-1.5 font-medium">{run.provider_name}</td>
                            <td className="py-1.5">{run.status}</td>
                            <td className="py-1.5">{run.fetched_count}</td>
                            <td className="py-1.5">{run.created_count}</td>
                            <td className="py-1.5">{run.deduplicated_count}</td>
                            <td className="py-1.5">{run.expired_count}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </section>
          </div>
        )}
      </main>
    </div>
  );
}
