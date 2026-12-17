"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Shield, ShieldAlert } from "lucide-react";
import AppShell from "@/components/layout/AppShell";
import { Badge, Button, Card, EmptyState, LoadingSpinner, Select, SeverityBadge } from "@/components/ui/Primitives";
import { apiRequest } from "@/lib/apiClient";
import { useAuth } from "@/contexts/AuthContext";

export default function SecurityDashboardPage() {
  const { activeOrgId, addToast } = useAuth();
  const queryClient = useQueryClient();
  const [severity, setSeverity] = useState("");
  const [selectedRepoId, setSelectedRepoId] = useState("");
  const [snippetPath, setSnippetPath] = useState("app/sample_check.py");
  const [snippetCode, setSnippetCode] = useState("import subprocess\nsubprocess.run('ls', shell=True)\n");

  const { data: reposData } = useQuery({
    queryKey: ["repositories", activeOrgId],
    queryFn: () => apiRequest("/repositories?page=1&page_size=50"),
    enabled: !!activeOrgId,
  });

  const { data, isLoading } = useQuery({
    queryKey: ["vulnerabilities", activeOrgId, severity, selectedRepoId],
    queryFn: () => {
      const p = new URLSearchParams();
      if (severity) p.set("severity", severity);
      if (selectedRepoId) p.set("repository_id", selectedRepoId);
      return apiRequest(`/security/vulnerabilities?${p.toString()}`);
    },
    enabled: !!activeOrgId,
  });

  const scanMutation = useMutation({
    mutationFn: () =>
      apiRequest("/security/scan", {
        method: "POST",
        body: JSON.stringify({
          repository_id: selectedRepoId || reposData?.items?.[0]?.id,
          files: { [snippetPath]: snippetCode },
        }),
      }),
    onSuccess: (res) => {
      addToast(`Scan finished: ${res.findings_count} issue(s) found (Security Score ${res.security_score}%)`, "success");
      queryClient.invalidateQueries({ queryKey: ["vulnerabilities"] });
    },
    onError: (err) => addToast(err.message, "error"),
  });

  const summary = data?.summary || {};
  const items = data?.items || [];
  const repos = reposData?.items || [];

  return (
    <AppShell
      title="Security Intelligence"
      subtitle="Bandit, Semgrep, OWASP static analysis, secret scanning, and OSV CVE telemetry"
    >
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
        {[
          ["Total Findings", summary.total ?? 0, "text-foreground"],
          ["Critical", summary.critical ?? 0, "text-red-400"],
          ["High", summary.high ?? 0, "text-orange-400"],
          ["Medium", summary.medium ?? 0, "text-amber-400"],
          ["Avg Risk Score", summary.average_risk_score ?? 0, "text-indigo-400"],
        ].map(([label, val, cls]) => (
          <Card key={label}>
            <p className="text-xs text-zinc-400">{label}</p>
            <p className={`text-2xl font-bold mt-1 ${cls}`}>{val}</p>
          </Card>
        ))}
      </div>

      <Card className="space-y-3">
        <h2 className="text-sm font-semibold">Run On-Demand SAST & Secret Scan</h2>
        <div className="grid md:grid-cols-3 gap-3">
          <Select value={selectedRepoId || repos[0]?.id || ""} onChange={(e) => setSelectedRepoId(e.target.value)}>
            <option value="">Select repository...</option>
            {repos.map((r) => (
              <option key={r.id} value={r.id}>
                {r.full_name}
              </option>
            ))}
          </Select>
          <input
            className="rounded-lg border border-border bg-background px-3 py-2 text-xs font-mono"
            value={snippetPath}
            onChange={(e) => setSnippetPath(e.target.value)}
            placeholder="File path"
          />
          <Button
            onClick={() => scanMutation.mutate()}
            disabled={scanMutation.isPending || (!selectedRepoId && !repos[0]?.id)}
          >
            <ShieldAlert className="h-4 w-4" />
            {scanMutation.isPending ? "Scanning..." : "Scan Code"}
          </Button>
        </div>
        <textarea
          rows={4}
          className="w-full rounded-lg border border-border bg-zinc-950 p-3 text-xs font-mono text-zinc-200"
          value={snippetCode}
          onChange={(e) => setSnippetCode(e.target.value)}
        />
      </Card>

      <div className="flex flex-wrap gap-3 items-center justify-between">
        <h2 className="text-sm font-semibold">Detected Vulnerabilities</h2>
        <div className="flex gap-2">
          <Select value={severity} onChange={(e) => setSeverity(e.target.value)}>
            <option value="">All Severities</option>
            <option value="critical">Critical</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </Select>
        </div>
      </div>

      {isLoading ? (
        <LoadingSpinner />
      ) : items.length === 0 ? (
        <EmptyState
          icon={Shield}
          title="No vulnerabilities detected"
          description="Run an on-demand scan or analyze a pull request to inspect OWASP, Bandit, and secret findings."
        />
      ) : (
        <Card className="p-0 overflow-hidden">
          <div className="divide-y divide-border">
            {items.map((v) => (
              <Link
                key={v.id}
                href={`/security/${v.id}`}
                className="p-4 flex flex-wrap items-center justify-between gap-3 hover:bg-elevated/40"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <SeverityBadge severity={v.severity} />
                    <span className="text-sm font-medium">{v.category}</span>
                    <Badge tone="neutral">{v.scanner}</Badge>
                  </div>
                  <p className="text-xs text-zinc-400 font-mono mt-1">
                    {v.repository_full_name} · {v.file_path}:{v.line_number}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  {v.owasp_category && <Badge tone="accent">{v.owasp_category}</Badge>}
                  <Badge tone={v.status === "resolved" ? "success" : "neutral"}>{v.status}</Badge>
                </div>
              </Link>
            ))}
          </div>
        </Card>
      )}
    </AppShell>
  );
}
