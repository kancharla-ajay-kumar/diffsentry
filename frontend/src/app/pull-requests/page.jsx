"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { GitPullRequest, Search } from "lucide-react";
import AppShell from "@/components/layout/AppShell";
import { Badge, Button, Card, EmptyState, Input, LoadingSpinner, Select } from "@/components/ui/Primitives";
import { apiRequest } from "@/lib/apiClient";
import { useAuth } from "@/contexts/AuthContext";

export default function PullRequestsPage() {
  const { activeOrgId } = useAuth();
  const [search, setSearch] = useState("");
  const [stateFilter, setStateFilter] = useState("");
  const [page, setPage] = useState(1);

  const { data, isLoading } = useQuery({
    queryKey: ["pull-requests", activeOrgId, search, stateFilter, page],
    queryFn: () => {
      const params = new URLSearchParams({ page: String(page), page_size: "15" });
      if (search) params.set("search", search);
      if (stateFilter) params.set("state", stateFilter);
      return apiRequest(`/pull-requests?${params.toString()}`);
    },
    enabled: !!activeOrgId,
  });

  const items = data?.items || [];

  return (
    <AppShell
      title="Pull Requests"
      subtitle="Inspect pull requests, trigger AI reviews, and monitor quality gate status"
    >
      <div className="flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[220px] max-w-md">
          <Search className="h-4 w-4 text-zinc-500 absolute left-3 top-2.5" />
          <Input
            placeholder="Filter pull requests by title..."
            className="pl-9"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
          />
        </div>
        <Select value={stateFilter} onChange={(e) => setStateFilter(e.target.value)}>
          <option value="">All States</option>
          <option value="open">Open</option>
          <option value="closed">Closed</option>
        </Select>
      </div>

      {isLoading ? (
        <LoadingSpinner label="Loading pull requests..." />
      ) : items.length === 0 ? (
        <EmptyState
          icon={GitPullRequest}
          title="No pull requests available"
          description="Sync a connected GitHub repository or receive a GitHub webhook event to inspect pull requests."
          action={
            <Link href="/repositories">
              <Button size="sm">Go to Repositories</Button>
            </Link>
          }
        />
      ) : (
        <Card className="p-0 overflow-hidden">
          <div className="divide-y divide-border">
            {items.map((pr) => (
              <Link
                key={pr.id}
                href={`/pull-requests/${pr.id}`}
                className="flex flex-wrap items-center justify-between gap-4 p-4 hover:bg-elevated/40 transition-colors"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <Badge tone={pr.state === "open" ? "success" : "neutral"}>{pr.state}</Badge>
                    <span className="text-sm font-semibold truncate">
                      #{pr.number} {pr.title}
                    </span>
                  </div>
                  <p className="text-xs text-zinc-400 mt-1">
                    {pr.repository_full_name} · {pr.head_branch} → {pr.base_branch} · +{pr.additions}/-{pr.deletions} ({pr.changed_files_count} files)
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge tone={pr.risk_score >= 70 ? "critical" : pr.risk_score >= 40 ? "medium" : "success"}>
                    Risk {pr.risk_score}
                  </Badge>
                  {pr.latest_review ? (
                    <Badge tone={pr.latest_review.quality_gate_status === "failed" ? "critical" : "accent"}>
                      {pr.latest_review.total_findings} findings · Gate {pr.latest_review.quality_gate_status}
                    </Badge>
                  ) : (
                    <Badge tone="neutral">Not Reviewed</Badge>
                  )}
                </div>
              </Link>
            ))}
          </div>
        </Card>
      )}
    </AppShell>
  );
}
