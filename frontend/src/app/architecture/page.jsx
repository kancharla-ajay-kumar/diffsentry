"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Boxes } from "lucide-react";
import AppShell from "@/components/layout/AppShell";
import { Badge, Card, EmptyState, LoadingSpinner, Select } from "@/components/ui/Primitives";
import { apiRequest } from "@/lib/apiClient";
import { useAuth } from "@/contexts/AuthContext";

export default function RepositoryArchitecturePage() {
  const { activeOrgId } = useAuth();
  const [repoId, setRepoId] = useState("");

  const { data: reposData } = useQuery({
    queryKey: ["repositories", activeOrgId],
    queryFn: () => apiRequest("/repositories?page=1&page_size=50"),
    enabled: !!activeOrgId,
  });

  const activeRepoId = repoId || reposData?.items?.[0]?.id || "";

  const { data: detail, isLoading } = useQuery({
    queryKey: ["repo-architecture", activeRepoId],
    queryFn: () => apiRequest(`/repositories/${activeRepoId}`),
    enabled: !!activeRepoId,
  });

  const files = detail?.file_metrics || [];

  return (
    <AppShell
      title="Repository Architecture"
      subtitle="AST-extracted modules, symbols, complexity distribution, and architecture summaries"
    >
      <Select value={activeRepoId} onChange={(e) => setRepoId(e.target.value)} className="max-w-sm">
        <option value="">Select repository...</option>
        {(reposData?.items || []).map((r) => (
          <option key={r.id} value={r.id}>
            {r.full_name}
          </option>
        ))}
      </Select>

      {isLoading ? (
        <LoadingSpinner />
      ) : !detail ? (
        <EmptyState
          icon={Boxes}
          title="No repository selected"
          description="Import and sync a repository to inspect its parsed AST symbols and module architecture."
        />
      ) : (
        <>
          <Card>
            <h2 className="text-sm font-semibold mb-1">System Summary</h2>
            <p className="text-xs text-zinc-300">{detail.metrics?.architecture_summary}</p>
          </Card>

          <div className="grid md:grid-cols-2 gap-4">
            {files.map((fm) => (
              <Card key={fm.id} className="space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-mono font-semibold truncate">{fm.file_path}</span>
                  <Badge tone="accent">{fm.language}</Badge>
                </div>
                <p className="text-[11px] text-zinc-400">
                  {fm.loc} LOC · Complexity {fm.complexity_score} · {fm.dependencies?.length || 0} imports
                </p>
                <div className="flex flex-wrap gap-1">
                  {(fm.symbols || []).slice(0, 8).map((s, idx) => (
                    <Badge key={idx} tone="neutral">
                      {s.type}: {s.name}
                    </Badge>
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
