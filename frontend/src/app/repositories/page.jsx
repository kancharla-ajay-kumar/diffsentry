"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { GitBranch, Plus, RefreshCw, Search, Trash2 } from "lucide-react";
import AppShell from "@/components/layout/AppShell";
import {
  Badge,
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  Input,
  LoadingSpinner,
} from "@/components/ui/Primitives";
import { apiRequest } from "@/lib/apiClient";
import { useAuth } from "@/contexts/AuthContext";

export default function RepositoriesPage() {
  const { activeOrgId, addToast } = useAuth();
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [repoInput, setRepoInput] = useState("");
  const [disconnectTarget, setDisconnectTarget] = useState(null);

  const { data, isLoading } = useQuery({
    queryKey: ["repositories", activeOrgId, search, page],
    queryFn: () =>
      apiRequest(`/repositories?page=${page}&page_size=12${search ? `&search=${encodeURIComponent(search)}` : ""}`),
    enabled: !!activeOrgId,
  });

  const importMutation = useMutation({
    mutationFn: (fullName) =>
      apiRequest("/repositories/import", {
        method: "POST",
        body: JSON.stringify({ full_name: fullName, sync_immediately: true }),
      }),
    onSuccess: (res) => {
      addToast(`Imported and synced ${res.full_name}`, "success");
      setRepoInput("");
      queryClient.invalidateQueries({ queryKey: ["repositories"] });
    },
    onError: (err) => addToast(err.message, "error"),
  });

  const syncMutation = useMutation({
    mutationFn: (repoId) => apiRequest(`/repositories/${repoId}/sync`, { method: "POST" }),
    onSuccess: (res) => {
      addToast(`Synced ${res.repository} (${res.pull_requests_synced} PRs)`, "success");
      queryClient.invalidateQueries({ queryKey: ["repositories"] });
    },
    onError: (err) => addToast(err.message, "error"),
  });

  const disconnectMutation = useMutation({
    mutationFn: (repoId) => apiRequest(`/repositories/${repoId}`, { method: "DELETE" }),
    onSuccess: () => {
      addToast("Repository disconnected", "info");
      setDisconnectTarget(null);
      queryClient.invalidateQueries({ queryKey: ["repositories"] });
    },
    onError: (err) => addToast(err.message, "error"),
  });

  const items = data?.items || [];

  return (
    <AppShell
      title="Repositories"
      subtitle="Import GitHub repositories, synchronize branches & PRs, and monitor health scores"
    >
      <Card>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (repoInput.trim()) importMutation.mutate(repoInput.trim());
          }}
          className="flex flex-col sm:flex-row gap-3"
        >
          <Input
            placeholder="Import GitHub repository by owner/repo (e.g. tiangolo/fastapi)"
            value={repoInput}
            onChange={(e) => setRepoInput(e.target.value)}
            required
          />
          <Button type="submit" disabled={importMutation.isPending} className="shrink-0">
            <Plus className="h-4 w-4" />
            {importMutation.isPending ? "Importing..." : "Import & Sync"}
          </Button>
        </form>
      </Card>

      <div className="flex items-center justify-between gap-4">
        <div className="relative max-w-sm w-full">
          <Search className="h-4 w-4 text-zinc-500 absolute left-3 top-2.5" />
          <Input
            placeholder="Search repositories..."
            className="pl-9"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
          />
        </div>
        <span className="text-xs text-zinc-400">{data?.total ?? 0} repositories</span>
      </div>

      {isLoading ? (
        <LoadingSpinner label="Loading repositories..." />
      ) : items.length === 0 ? (
        <EmptyState
          icon={GitBranch}
          title="No connected repositories"
          description="Import a GitHub repository above or authorize via GitHub OAuth to start analyzing PRs and security."
        />
      ) : (
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
          {items.map((repo) => (
            <Card key={repo.id} className="flex flex-col justify-between space-y-4">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <Link href={`/repositories/${repo.id}`} className="text-sm font-semibold hover:text-indigo-400 truncate">
                    {repo.full_name}
                  </Link>
                  <Badge tone={repo.is_private ? "medium" : "neutral"}>{repo.is_private ? "Private" : "Public"}</Badge>
                </div>
                <p className="text-xs text-zinc-400 mt-1 line-clamp-2">{repo.description || "No description provided."}</p>
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {repo.language && <Badge tone="accent">{repo.language}</Badge>}
                  <Badge tone="success">Health {repo.health_score}%</Badge>
                  <Badge tone={repo.open_vulnerabilities_count > 0 ? "critical" : "neutral"}>
                    {repo.open_vulnerabilities_count} vulns
                  </Badge>
                </div>
              </div>

              <div className="flex items-center justify-between pt-3 border-t border-border">
                <Link href={`/repositories/${repo.id}`} className="text-xs text-indigo-400 hover:underline">
                  Inspect →
                </Link>
                <div className="flex items-center gap-1.5">
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => syncMutation.mutate(repo.id)}
                    disabled={syncMutation.isPending}
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                    Sync
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    aria-label={`Disconnect ${repo.full_name}`}
                    onClick={() => setDisconnectTarget(repo)}
                  >
                    <Trash2 className="h-3.5 w-3.5 text-red-400" />
                  </Button>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}

      {data?.total > 12 && (
        <div className="flex justify-end gap-2">
          <Button variant="secondary" size="sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
            Previous
          </Button>
          <Button variant="secondary" size="sm" disabled={page * 12 >= data.total} onClick={() => setPage((p) => p + 1)}>
            Next
          </Button>
        </div>
      )}

      <ConfirmDialog
        open={!!disconnectTarget}
        title="Disconnect Repository"
        description={`Are you sure you want to disconnect ${disconnectTarget?.full_name}? Historical audit logs are preserved.`}
        confirmLabel="Disconnect"
        onCancel={() => setDisconnectTarget(null)}
        onConfirm={() => disconnectMutation.mutate(disconnectTarget.id)}
      />
    </AppShell>
  );
}
