"use client";

import React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  AlertOctagon,
  GitBranch,
  GitPullRequest,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import AppShell from "@/components/layout/AppShell";
import { Badge, Button, Card, EmptyState, LoadingSpinner } from "@/components/ui/Primitives";
import { apiRequest } from "@/lib/apiClient";
import { useAuth } from "@/contexts/AuthContext";

export default function DashboardPage() {
  const { activeOrgId } = useAuth();

  const { data: analytics, isLoading: loadingAnalytics } = useQuery({
    queryKey: ["team-analytics", activeOrgId],
    queryFn: () => apiRequest("/analytics/team?days=30"),
    enabled: !!activeOrgId,
  });

  const { data: prsData } = useQuery({
    queryKey: ["recent-prs", activeOrgId],
    queryFn: () => apiRequest("/pull-requests?page=1&page_size=6"),
    enabled: !!activeOrgId,
  });

  const { data: notifData } = useQuery({
    queryKey: ["notifications", activeOrgId],
    queryFn: () => apiRequest("/analytics/notifications"),
    enabled: !!activeOrgId,
  });

  const kpis = analytics?.kpis || {};
  const trends = analytics?.trends || [];

  return (
    <AppShell
      title="Engineering Intelligence Overview"
      subtitle="Real-time repository health, pull request reviews, and security posture"
      actions={
        <Link href="/repositories">
          <Button size="sm">Import Repository</Button>
        </Link>
      }
    >
      {loadingAnalytics ? (
        <LoadingSpinner label="Loading workspace telemetry..." />
      ) : (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            {[
              {
                label: "Connected Repositories",
                value: kpis.connected_repositories ?? 0,
                icon: GitBranch,
                tone: "text-indigo-400",
              },
              {
                label: "PRs Analyzed",
                value: kpis.pull_requests_analyzed ?? 0,
                icon: GitPullRequest,
                tone: "text-sky-400",
              },
              {
                label: "Critical Vulnerabilities",
                value: kpis.critical_vulnerabilities ?? 0,
                icon: ShieldAlert,
                tone: "text-red-400",
              },
              {
                label: "Repository Health",
                value: `${kpis.repository_health ?? 100}%`,
                icon: Activity,
                tone: "text-emerald-400",
              },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <Card key={item.label}>
                  <div className="flex items-center justify-between">
                    <span className="text-xs text-zinc-400">{item.label}</span>
                    <Icon className={`h-4 w-4 ${item.tone}`} />
                  </div>
                  <p className="mt-2 text-2xl font-bold tracking-tight">{item.value}</p>
                </Card>
              );
            })}
          </div>

          <div className="grid lg:grid-cols-3 gap-6">
            <Card className="lg:col-span-2">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="text-sm font-semibold">Review & Findings Trend (30 Days)</h2>
                  <p className="text-xs text-zinc-400">Aggregated from real PostgreSQL review records</p>
                </div>
                <Badge tone="accent">
                  <Sparkles className="h-3 w-3" /> Live Telemetry
                </Badge>
              </div>
              {trends.length === 0 ? (
                <EmptyState
                  icon={Activity}
                  title="No review history yet"
                  description="Import a GitHub repository and run an AI pull request review to populate historical trends."
                  action={
                    <Link href="/repositories">
                      <Button size="sm">Connect Repository</Button>
                    </Link>
                  }
                />
              ) : (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={trends}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
                      <XAxis dataKey="date" stroke="#71717a" fontSize={11} />
                      <YAxis stroke="#71717a" fontSize={11} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#18181b",
                          borderColor: "#27272a",
                          borderRadius: 8,
                          fontSize: 12,
                        }}
                      />
                      <Area type="monotone" dataKey="findings" stroke="#6366f1" fill="#6366f1" fillOpacity={0.2} />
                      <Area type="monotone" dataKey="critical" stroke="#ef4444" fill="#ef4444" fillOpacity={0.2} />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Card>

            <Card className="space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold">Recent Alerts</h2>
                <Link href="/notifications" className="text-xs text-indigo-400 hover:underline">
                  View all
                </Link>
              </div>
              {!notifData?.items?.length ? (
                <p className="text-xs text-zinc-400">No alerts triggered yet. Reviews and policy violations appear here.</p>
              ) : (
                <div className="space-y-2.5">
                  {notifData.items.slice(0, 5).map((n) => (
                    <Link
                      key={n.id}
                      href={n.link || "/notifications"}
                      className="block rounded-lg border border-border bg-background p-3 hover:border-zinc-700"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-medium truncate">{n.title}</span>
                        <Badge tone={n.level === "danger" ? "critical" : n.level === "warning" ? "medium" : "success"}>
                          {n.level}
                        </Badge>
                      </div>
                      <p className="text-[11px] text-zinc-400 mt-1 line-clamp-2">{n.message}</p>
                    </Link>
                  ))}
                </div>
              )}
            </Card>
          </div>

          <Card className="space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold">Recent Pull Requests</h2>
              <Link href="/pull-requests" className="text-xs text-indigo-400 hover:underline">
                Browse all PRs →
              </Link>
            </div>
            {!prsData?.items?.length ? (
              <EmptyState
                icon={GitPullRequest}
                title="No pull requests synced"
                description="Sync a connected GitHub repository or configure webhooks to analyze incoming PRs."
              />
            ) : (
              <div className="divide-y divide-border">
                {prsData.items.map((pr) => (
                  <Link
                    key={pr.id}
                    href={`/pull-requests/${pr.id}`}
                    className="py-3 flex flex-wrap items-center justify-between gap-3 hover:bg-elevated/40 px-2 rounded-lg"
                  >
                    <div className="min-w-0">
                      <p className="text-sm font-medium truncate">
                        <span className="text-zinc-500 mr-2">#{pr.number}</span>
                        {pr.title}
                      </p>
                      <p className="text-xs text-zinc-500">
                        {pr.repository_full_name} · {pr.author_login} · +{pr.additions}/-{pr.deletions}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge tone={pr.risk_score >= 70 ? "critical" : pr.risk_score >= 40 ? "medium" : "success"}>
                        <AlertOctagon className="h-3 w-3" /> Risk {pr.risk_score}
                      </Badge>
                      {pr.latest_review && (
                        <Badge tone={pr.latest_review.quality_gate_status === "failed" ? "critical" : "success"}>
                          Gate: {pr.latest_review.quality_gate_status}
                        </Badge>
                      )}
                    </div>
                  </Link>
                ))}
              </div>
            )}
          </Card>
        </>
      )}
    </AppShell>
  );
}
