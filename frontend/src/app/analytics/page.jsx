"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { BarChart, Bar, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import AppShell from "@/components/layout/AppShell";
import { Card, LoadingSpinner, Select } from "@/components/ui/Primitives";
import { apiRequest } from "@/lib/apiClient";
import { useAuth } from "@/contexts/AuthContext";

export default function TeamAnalyticsPage() {
  const { activeOrgId } = useAuth();
  const [days, setDays] = useState("30");
  const [repoId, setRepoId] = useState("");
  const [severity, setSeverity] = useState("");

  const { data: reposData } = useQuery({
    queryKey: ["repositories", activeOrgId],
    queryFn: () => apiRequest("/repositories?page=1&page_size=50"),
    enabled: !!activeOrgId,
  });

  const { data, isLoading } = useQuery({
    queryKey: ["team-analytics-full", activeOrgId, days, repoId, severity],
    queryFn: () => {
      const p = new URLSearchParams({ days });
      if (repoId) p.set("repository_id", repoId);
      if (severity) p.set("severity", severity);
      return apiRequest(`/analytics/team?${p.toString()}`);
    },
    enabled: !!activeOrgId,
  });

  const kpis = data?.kpis || {};
  const sevData = data?.severity_breakdown || [];

  return (
    <AppShell
      title="Team Engineering Analytics"
      subtitle="Organization-scoped review velocity, finding precision, security posture, and AI usage"
    >
      <div className="flex flex-wrap gap-3">
        <Select value={days} onChange={(e) => setDays(e.target.value)}>
          <option value="7">Last 7 days</option>
          <option value="30">Last 30 days</option>
          <option value="90">Last 90 days</option>
        </Select>
        <Select value={repoId} onChange={(e) => setRepoId(e.target.value)}>
          <option value="">All Repositories</option>
          {(reposData?.items || []).map((r) => (
            <option key={r.id} value={r.id}>
              {r.full_name}
            </option>
          ))}
        </Select>
        <Select value={severity} onChange={(e) => setSeverity(e.target.value)}>
          <option value="">All Severities</option>
          <option value="critical">Critical</option>
          <option value="high">High</option>
          <option value="medium">Medium</option>
          <option value="low">Low</option>
        </Select>
      </div>

      {isLoading ? (
        <LoadingSpinner />
      ) : (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            {[
              ["Total Reviews", kpis.total_reviews ?? 0],
              ["Total Findings", kpis.total_findings ?? 0],
              ["Bugs Detected", kpis.bugs_detected ?? 0],
              ["Security Issues", kpis.security_issues ?? 0],
              ["Avg Duration", `${kpis.avg_review_duration_ms ?? 0} ms`],
              ["Acceptance Rate", `${Math.round((kpis.acceptance_rate ?? 0) * 100)}%`],
              ["False Positive Rate", `${Math.round((kpis.false_positive_rate ?? 0) * 100)}%`],
              ["Estimated AI Cost", `$${kpis.estimated_ai_cost_usd ?? 0}`],
            ].map(([k, v]) => (
              <Card key={k}>
                <p className="text-xs text-zinc-400">{k}</p>
                <p className="text-xl font-bold mt-1">{v}</p>
              </Card>
            ))}
          </div>

          <Card>
            <h2 className="text-sm font-semibold mb-4">Findings by Severity</h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={sevData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
                  <XAxis dataKey="severity" stroke="#71717a" fontSize={12} />
                  <YAxis stroke="#71717a" fontSize={12} />
                  <Tooltip contentStyle={{ backgroundColor: "#18181b", borderColor: "#27272a", borderRadius: 8 }} />
                  <Bar dataKey="count" fill="#6366f1" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>
        </>
      )}
    </AppShell>
  );
}
