"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Network } from "lucide-react";
import AppShell from "@/components/layout/AppShell";
import { Badge, Card, EmptyState, Input, LoadingSpinner, Select } from "@/components/ui/Primitives";
import { apiRequest } from "@/lib/apiClient";
import { useAuth } from "@/contexts/AuthContext";

export default function ChangeImpactGraphPage() {
  const { activeOrgId } = useAuth();
  const [repoId, setRepoId] = useState("");
  const [targetFiles, setTargetFiles] = useState("");

  const { data: reposData } = useQuery({
    queryKey: ["repositories", activeOrgId],
    queryFn: () => apiRequest("/repositories?page=1&page_size=50"),
    enabled: !!activeOrgId,
  });

  const activeRepoId = repoId || reposData?.items?.[0]?.id || "";

  const { data: impact, isLoading } = useQuery({
    queryKey: ["change-impact", activeRepoId, targetFiles],
    queryFn: () =>
      apiRequest(
        `/repositories/${activeRepoId}/impact${targetFiles ? `?files=${encodeURIComponent(targetFiles)}` : ""}`
      ),
    enabled: !!activeRepoId,
  });

  const nodes = impact?.nodes || [];
  const edges = impact?.edges || [];
  const summary = impact?.impact_summary || {};

  return (
    <AppShell
      title="Change Impact Graph"
      subtitle="Interactive dependency topology showing affected modules, APIs, and related tests"
    >
      <Card className="grid md:grid-cols-2 gap-3">
        <Select value={activeRepoId} onChange={(e) => setRepoId(e.target.value)}>
          <option value="">Select repository...</option>
          {(reposData?.items || []).map((r) => (
            <option key={r.id} value={r.id}>
              {r.full_name}
            </option>
          ))}
        </Select>
        <Input
          placeholder="Target changed files (comma-separated, e.g. app/payments.py)"
          value={targetFiles}
          onChange={(e) => setTargetFiles(e.target.value)}
        />
      </Card>

      {isLoading ? (
        <LoadingSpinner />
      ) : nodes.length === 0 ? (
        <EmptyState
          icon={Network}
          title="No indexed dependency graph yet"
          description="Sync or index a repository to build its AST import and dependency graph."
        />
      ) : (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <Card>
              <p className="text-xs text-zinc-400">Impact Scope</p>
              <p className="text-xl font-bold uppercase mt-1">{summary.scope || "low"}</p>
            </Card>
            <Card>
              <p className="text-xs text-zinc-400">Graph Nodes</p>
              <p className="text-xl font-bold mt-1">{summary.total_nodes}</p>
            </Card>
            <Card>
              <p className="text-xs text-zinc-400">Dependency Edges</p>
              <p className="text-xl font-bold mt-1">{summary.total_edges}</p>
            </Card>
            <Card>
              <p className="text-xs text-zinc-400">Affected Modules</p>
              <p className="text-xl font-bold mt-1">{summary.affected_modules?.length || 0}</p>
            </Card>
          </div>

          <Card className="space-y-4">
            <h2 className="text-sm font-semibold">Interactive Dependency Topology</h2>
            <svg viewBox="0 0 800 340" className="w-full h-72 rounded-xl bg-zinc-950 border border-border">
              {nodes.slice(0, 14).map((node, idx) => {
                const angle = (idx / Math.max(1, Math.min(14, nodes.length))) * Math.PI * 2;
                const x = 400 + Math.cos(angle) * 240;
                const y = 170 + Math.sin(angle) * 115;
                node._x = x;
                node._y = y;
                return null;
              })}
              {edges.map((e, i) => {
                const src = nodes.find((n) => n.id === e.source);
                const tgt = nodes.find((n) => n.id === e.target);
                if (!src?._x || !tgt?._x) return null;
                return (
                  <line
                    key={i}
                    x1={src._x}
                    y1={src._y}
                    x2={tgt._x}
                    y2={tgt._y}
                    stroke="#4f46e5"
                    strokeOpacity="0.45"
                    strokeWidth="1.5"
                  />
                );
              })}
              {nodes.slice(0, 14).map((node) => (
                <g key={node.id} transform={`translate(${node._x}, ${node._y})`}>
                  <circle
                    r={node.is_changed ? 16 : 12}
                    fill={node.is_changed ? "#ef4444" : node.node_type === "test" ? "#10b981" : "#6366f1"}
                    fillOpacity="0.85"
                  />
                  <text y="24" textAnchor="middle" fill="#e4e4e7" fontSize="10">
                    {node.label}
                  </text>
                </g>
              ))}
            </svg>
            <div className="grid md:grid-cols-3 gap-4 text-xs">
              <div>
                <p className="font-semibold mb-1.5">Affected Modules</p>
                <div className="flex flex-wrap gap-1">
                  {(summary.affected_modules || []).map((m) => (
                    <Badge key={m} tone="medium">
                      {m}
                    </Badge>
                  ))}
                </div>
              </div>
              <div>
                <p className="font-semibold mb-1.5">Affected APIs</p>
                <div className="flex flex-wrap gap-1">
                  {(summary.affected_apis || []).map((m) => (
                    <Badge key={m} tone="critical">
                      {m}
                    </Badge>
                  ))}
                </div>
              </div>
              <div>
                <p className="font-semibold mb-1.5">Related Tests</p>
                <div className="flex flex-wrap gap-1">
                  {(summary.related_tests || []).map((m) => (
                    <Badge key={m} tone="success">
                      {m}
                    </Badge>
                  ))}
                </div>
              </div>
            </div>
          </Card>
        </>
      )}
    </AppShell>
  );
}
