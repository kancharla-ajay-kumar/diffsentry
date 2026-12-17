"use client";

import React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Activity } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import AppShell from "@/components/layout/AppShell";
import { Badge, Card, EmptyState, LoadingSpinner } from "@/components/ui/Primitives";
import { apiRequest } from "@/lib/apiClient";
import { useAuth } from "@/contexts/AuthContext";

export default function BugPredictionDashboardPage() {
  const { activeOrgId } = useAuth();

  const { data, isLoading } = useQuery({
    queryKey: ["bug-predictions", activeOrgId],
    queryFn: () => apiRequest("/security/predictions"),
    enabled: !!activeOrgId,
  });

  const items = data?.items || [];

  return (
    <AppShell
      title="Bug & Regression Prediction"
      subtitle="Explainable defect risk scoring driven by churn, AST complexity, contributor dispersion, and dependency coupling"
    >
      {isLoading ? (
        <LoadingSpinner />
      ) : items.length === 0 ? (
        <EmptyState
          icon={Activity}
          title="No predictions calculated yet"
          description="Run an AI review on any pull request to generate explainable file, PR, and repository risk predictions."
        />
      ) : (
        <>
          <Card>
            <h2 className="text-sm font-semibold mb-4">PR Risk Score Distribution</h2>
            <div className="h-60">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={items.slice(0, 10)}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
                  <XAxis dataKey="file_path" stroke="#71717a" fontSize={10} />
                  <YAxis domain={[0, 100]} stroke="#71717a" fontSize={11} />
                  <Tooltip
                    contentStyle={{ backgroundColor: "#18181b", borderColor: "#27272a", borderRadius: 8 }}
                  />
                  <Bar dataKey="pr_risk_score" fill="#6366f1" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <div className="space-y-4">
            {items.map((p) => (
              <Card key={p.id} className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="text-sm font-semibold">{p.repository_full_name}</p>
                    <p className="text-xs font-mono text-zinc-400">{p.file_path || "Pull Request Aggregate"}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge tone={p.pr_risk_score >= 70 ? "critical" : p.pr_risk_score >= 40 ? "medium" : "success"}>
                      PR Risk {p.pr_risk_score}/100
                    </Badge>
                    <Badge tone="accent">Regression {Math.round(p.regression_likelihood * 100)}%</Badge>
                    {p.pull_request_id && (
                      <Link href={`/pull-requests/${p.pull_request_id}`} className="text-xs text-indigo-400 hover:underline">
                        Inspect PR →
                      </Link>
                    )}
                  </div>
                </div>
                <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-2">
                  {(p.contributing_factors || []).map((f) => (
                    <div key={f.factor} className="p-2.5 rounded-lg bg-background border border-border text-xs">
                      <p className="text-zinc-400">{f.factor}</p>
                      <p className="font-semibold mt-0.5">+{f.contribution} pts</p>
                      <p className="text-[11px] text-zinc-500">Signal: {f.value}</p>
                    </div>
                  ))}
                </div>
              </Card>
            ))}
          </div>
        </>
      )}
    </AppShell>
  );
}
