"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { Cpu } from "lucide-react";
import AppShell from "@/components/layout/AppShell";
import { Badge, Card, EmptyState, LoadingSpinner } from "@/components/ui/Primitives";
import { apiRequest } from "@/lib/apiClient";
import { useAuth } from "@/contexts/AuthContext";

export default function AIUsageAnalyticsPage() {
  const { activeOrgId } = useAuth();

  const { data, isLoading } = useQuery({
    queryKey: ["ai-usage", activeOrgId],
    queryFn: () => apiRequest("/analytics/ai-usage"),
    enabled: !!activeOrgId,
  });

  if (isLoading) {
    return (
      <AppShell title="AI Usage & LLM Observability">
        <LoadingSpinner />
      </AppShell>
    );
  }

  const models = data?.models_summary || [];
  const calls = data?.recent_calls || [];

  return (
    <AppShell
      title="AI Usage & LLM Observability"
      subtitle="Token consumption, latency, retry counts, fallback behavior, and model precision evaluations"
    >
      <div className="grid sm:grid-cols-4 gap-4">
        <Card>
          <p className="text-xs text-zinc-400">Active Provider</p>
          <p className="text-lg font-semibold mt-1 uppercase">{data?.active_provider || "groq"}</p>
        </Card>
        <Card>
          <p className="text-xs text-zinc-400">Primary Model</p>
          <p className="text-sm font-mono font-semibold mt-1 truncate">{data?.default_model}</p>
        </Card>
        <Card>
          <p className="text-xs text-zinc-400">Fallback Model</p>
          <p className="text-sm font-mono font-semibold mt-1 truncate">{data?.fallback_model}</p>
        </Card>
        <Card>
          <p className="text-xs text-zinc-400">Provider Status</p>
          <div className="mt-2">
            <Badge tone={data?.llm_configured ? "success" : "medium"}>
              {data?.llm_configured ? "API Key Active" : "Static-Only Mode (Key Unset)"}
            </Badge>
          </div>
        </Card>
      </div>

      {models.length === 0 ? (
        <EmptyState
          icon={Cpu}
          title="No LLM telemetry recorded yet"
          description="Trigger a pull request AI review to inspect model latency, token usage, and estimated cost."
        />
      ) : (
        <Card className="p-0 overflow-hidden">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-border bg-elevated/60 text-zinc-400">
              <tr>
                <th className="p-3">Model</th>
                <th className="p-3">Requests</th>
                <th className="p-3">Failures / Retries</th>
                <th className="p-3">Input / Output Tokens</th>
                <th className="p-3">Avg Latency</th>
                <th className="p-3">Est. Cost</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {models.map((m) => (
                <tr key={m.model_name}>
                  <td className="p-3 font-mono font-medium">{m.model_name}</td>
                  <td className="p-3">{m.requests}</td>
                  <td className="p-3">
                    {m.failures} / {m.retries}
                  </td>
                  <td className="p-3">
                    {m.input_tokens} / {m.output_tokens}
                  </td>
                  <td className="p-3">{m.avg_latency_ms} ms</td>
                  <td className="p-3">${m.total_cost_usd}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      {calls.length > 0 && (
        <Card className="space-y-3">
          <h2 className="text-sm font-semibold">Recent LLM Invocations</h2>
          <div className="divide-y divide-border text-xs">
            {calls.slice(0, 12).map((c) => (
              <div key={c.id} className="py-2.5 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-mono font-medium">{c.model_name}</span>
                  <span className="text-zinc-500 ml-2">
                    {c.input_tokens + c.output_tokens} tokens · {c.latency_ms} ms
                  </span>
                </div>
                <Badge tone={c.success ? "success" : "critical"}>{c.success ? "Success" : "Failed"}</Badge>
              </div>
            ))}
          </div>
        </Card>
      )}
    </AppShell>
  );
}
