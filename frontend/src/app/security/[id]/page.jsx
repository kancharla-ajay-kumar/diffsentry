"use client";

import React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import AppShell from "@/components/layout/AppShell";
import { Badge, Button, Card, LoadingSpinner, SeverityBadge } from "@/components/ui/Primitives";
import { apiRequest } from "@/lib/apiClient";
import { useAuth } from "@/contexts/AuthContext";

export default function VulnerabilityDetailsPage() {
  const { id } = useParams();
  const { addToast } = useAuth();
  const queryClient = useQueryClient();

  const { data: v, isLoading } = useQuery({
    queryKey: ["vulnerability-detail", id],
    queryFn: () => apiRequest(`/security/vulnerabilities/${id}`),
    enabled: !!id,
  });

  const statusMutation = useMutation({
    mutationFn: (status) =>
      apiRequest(`/security/vulnerabilities/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      }),
    onSuccess: () => {
      addToast("Vulnerability status updated", "success");
      queryClient.invalidateQueries({ queryKey: ["vulnerability-detail", id] });
    },
    onError: (err) => addToast(err.message, "error"),
  });

  if (isLoading) {
    return (
      <AppShell title="Vulnerability Details">
        <LoadingSpinner />
      </AppShell>
    );
  }

  return (
    <AppShell
      title={v?.category || "Vulnerability"}
      subtitle={`${v?.repository_full_name || ""} · ${v?.file_path || ""}:${v?.line_number || 1}`}
      actions={
        <Link href="/security">
          <Button variant="secondary" size="sm">
            Back to Security
          </Button>
        </Link>
      }
    >
      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <SeverityBadge severity={v?.severity} />
            <Badge tone="accent">Scanner: {v?.scanner}</Badge>
            {v?.rule_id && <Badge tone="neutral">{v.rule_id}</Badge>}
            {v?.cve_id && <Badge tone="critical">{v.cve_id}</Badge>}
          </div>
          <Badge tone={v?.status === "resolved" ? "success" : "medium"}>Status: {v?.status}</Badge>
        </div>

        <div className="grid sm:grid-cols-2 gap-4 text-xs">
          <div className="p-3 rounded-lg bg-background border border-border">
            <span className="text-zinc-400">OWASP Classification</span>
            <p className="font-medium mt-1">{v?.owasp_category || "General Security"}</p>
          </div>
          <div className="p-3 rounded-lg bg-background border border-border">
            <span className="text-zinc-400">Risk Score</span>
            <p className="font-medium mt-1">{v?.risk_score} / 100</p>
          </div>
        </div>

        <div>
          <h3 className="text-xs font-semibold uppercase text-zinc-400 mb-2">Code Evidence</h3>
          <pre className="p-3 rounded-lg bg-zinc-950 border border-border text-xs font-mono overflow-x-auto">
            {v?.evidence || "No snippet captured."}
          </pre>
        </div>

        <div>
          <h3 className="text-xs font-semibold uppercase text-zinc-400 mb-2">Recommended Remediation</h3>
          <p className="text-sm text-zinc-200">{v?.remediation}</p>
        </div>

        <div className="flex flex-wrap gap-2 pt-2">
          <Button size="sm" onClick={() => statusMutation.mutate("resolved")}>
            Mark Resolved
          </Button>
          <Button size="sm" variant="secondary" onClick={() => statusMutation.mutate("false_positive")}>
            Mark False Positive
          </Button>
          <Button size="sm" variant="ghost" onClick={() => statusMutation.mutate("ignored")}>
            Ignore
          </Button>
        </div>
      </Card>
    </AppShell>
  );
}
