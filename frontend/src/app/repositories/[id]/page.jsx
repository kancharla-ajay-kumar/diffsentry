"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { RefreshCw, Search } from "lucide-react";
import AppShell from "@/components/layout/AppShell";
import { Badge, Button, Card, Input, LoadingSpinner } from "@/components/ui/Primitives";
import { apiRequest } from "@/lib/apiClient";
import { useAuth } from "@/contexts/AuthContext";

export default function RepositoryDetailsPage() {
  const { id } = useParams();
  const { addToast } = useAuth();
  const queryClient = useQueryClient();
  const [semanticQuery, setSemanticQuery] = useState("");
  const [searchResults, setSearchResults] = useState([]);

  const { data, isLoading } = useQuery({
    queryKey: ["repo-details", id],
    queryFn: () => apiRequest(`/repositories/${id}`),
    enabled: !!id,
  });

  const syncMutation = useMutation({
    mutationFn: () => apiRequest(`/repositories/${id}/sync`, { method: "POST" }),
    onSuccess: (res) => {
      addToast(`Synced ${res.pull_requests_synced} PRs & indexed ${res.index_stats?.indexed_files ?? 0} files`, "success");
      queryClient.invalidateQueries({ queryKey: ["repo-details", id] });
    },
    onError: (err) => addToast(err.message, "error"),
  });

  const handleSemanticSearch = async (e) => {
    e.preventDefault();
    if (!semanticQuery.trim()) return;
    try {
      const res = await apiRequest(`/repositories/${id}/search?q=${encodeURIComponent(semanticQuery.trim())}`);
      setSearchResults(res.results || []);
    } catch (err) {
      addToast(err.message, "error");
    }
  };

  if (isLoading) {
    return (
      <AppShell title="Repository Details">
        <LoadingSpinner label="Loading repository metadata..." />
      </AppShell>
    );
  }

  const repo = data?.repository || {};
  const metrics = data?.metrics || {};
  const fileMetrics = data?.file_metrics || [];
  const prs = data?.pull_requests || [];

  return (
    <AppShell
      title={repo.full_name || "Repository"}
      subtitle={`Default branch: ${repo.default_branch || "main"} · ${repo.language || "Multi-language"}`}
      actions={
        <Button size="sm" onClick={() => syncMutation.mutate()} disabled={syncMutation.isPending}>
          <RefreshCw className={`h-3.5 w-3.5 ${syncMutation.isPending ? "animate-spin" : ""}`} />
          Sync & Index
        </Button>
      }
    >
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <Card>
          <p className="text-xs text-zinc-400">Health Score</p>
          <p className="text-2xl font-bold mt-1">{metrics.health_score}%</p>
        </Card>
        <Card>
          <p className="text-xs text-zinc-400">Security Score</p>
          <p className="text-2xl font-bold mt-1">{metrics.security_score}%</p>
        </Card>
        <Card>
          <p className="text-xs text-zinc-400">Indexed Files</p>
          <p className="text-2xl font-bold mt-1">{metrics.total_files}</p>
        </Card>
        <Card>
          <p className="text-xs text-zinc-400">Total LOC</p>
          <p className="text-2xl font-bold mt-1">{metrics.total_loc}</p>
        </Card>
      </div>

      <Card className="space-y-3">
        <h2 className="text-sm font-semibold">Architecture Summary & Semantic Search (pgvector)</h2>
        <p className="text-xs text-zinc-400">{metrics.architecture_summary}</p>
        <form onSubmit={handleSemanticSearch} className="flex gap-2 pt-2">
          <Input
            placeholder="Semantic code search (e.g. authentication token verification, SQL query builder)"
            value={semanticQuery}
            onChange={(e) => setSemanticQuery(e.target.value)}
          />
          <Button type="submit" variant="secondary">
            <Search className="h-4 w-4" /> Search
          </Button>
        </form>
        {searchResults.length > 0 && (
          <div className="space-y-2 pt-2">
            {searchResults.map((r) => (
              <div key={r.id} className="p-3 rounded-lg border border-border bg-background">
                <div className="flex justify-between text-xs">
                  <span className="font-mono text-indigo-300">
                    {r.file_path}:{r.start_line}-{r.end_line} {r.symbol_name ? `(${r.symbol_name})` : ""}
                  </span>
                  <Badge tone="accent">Similarity {r.score}</Badge>
                </div>
                <pre className="mt-2 text-[11px] font-mono text-zinc-300 overflow-x-auto">{r.content}</pre>
              </div>
            ))}
          </div>
        )}
      </Card>

      <div className="grid lg:grid-cols-2 gap-6">
        <Card className="space-y-3">
          <h2 className="text-sm font-semibold">Branches ({repo.branches?.length || 0})</h2>
          <div className="flex flex-wrap gap-2">
            {(repo.branches || []).map((b) => (
              <Badge key={b} tone={b === repo.default_branch ? "accent" : "neutral"}>
                {b}
              </Badge>
            ))}
          </div>
          <h3 className="text-sm font-semibold pt-4">Complexity Hotspots</h3>
          <div className="divide-y divide-border">
            {fileMetrics.slice(0, 8).map((fm) => (
              <div key={fm.id} className="py-2 flex items-center justify-between text-xs">
                <span className="font-mono truncate pr-2">{fm.file_path}</span>
                <span className="text-zinc-400 shrink-0">
                  {fm.loc} LOC · Complexity {fm.complexity_score}
                </span>
              </div>
            ))}
          </div>
        </Card>

        <Card className="space-y-3">
          <h2 className="text-sm font-semibold">Pull Requests</h2>
          {prs.length === 0 ? (
            <p className="text-xs text-zinc-400">No pull requests found in this repository yet.</p>
          ) : (
            <div className="divide-y divide-border">
              {prs.map((pr) => (
                <Link
                  key={pr.id}
                  href={`/pull-requests/${pr.id}`}
                  className="py-2.5 flex items-center justify-between hover:bg-elevated/40 px-2 rounded-lg"
                >
                  <div className="min-w-0 pr-2">
                    <p className="text-xs font-medium truncate">
                      #{pr.number} {pr.title}
                    </p>
                    <p className="text-[11px] text-zinc-500">by {pr.author_login}</p>
                  </div>
                  <Badge tone={pr.risk_score >= 70 ? "critical" : "neutral"}>Risk {pr.risk_score}</Badge>
                </Link>
              ))}
            </div>
          )}
        </Card>
      </div>
    </AppShell>
  );
}
