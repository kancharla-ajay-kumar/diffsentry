"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Copy, Play, Sparkles, ThumbsDown, ThumbsUp, Wrench } from "lucide-react";
import AppShell from "@/components/layout/AppShell";
import { Badge, Button, Card, LoadingSpinner, SeverityBadge } from "@/components/ui/Primitives";
import { apiRequest } from "@/lib/apiClient";
import { useAuth } from "@/contexts/AuthContext";

export default function PullRequestDetailsPage() {
  const { id } = useParams();
  const { addToast } = useAuth();
  const queryClient = useQueryClient();
  const [patchPreview, setPatchPreview] = useState(null);
  const [copiedPatch, setCopiedPatch] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: ["pr-detail", id],
    queryFn: () => apiRequest(`/pull-requests/${id}`),
    enabled: !!id,
  });

  const reviewMutation = useMutation({
    mutationFn: () =>
      apiRequest(`/pull-requests/${id}/reviews`, {
        method: "POST",
        body: JSON.stringify({ async_mode: false, publish_to_github: false }),
      }),
    onSuccess: (res) => {
      addToast(`AI Review completed: ${res.total_findings} finding(s), Gate ${res.quality_gate_status}`, "success");
      queryClient.invalidateQueries({ queryKey: ["pr-detail", id] });
    },
    onError: (err) => addToast(err.message, "error"),
  });

  const feedbackMutation = useMutation({
    mutationFn: ({ findingId, verdict }) =>
      apiRequest(`/pull-requests/findings/${findingId}/feedback`, {
        method: "POST",
        body: JSON.stringify({ verdict }),
      }),
    onSuccess: (res) => {
      addToast(`Feedback recorded (Acceptance rate: ${Math.round(res.evaluation.acceptance_rate * 100)}%)`, "success");
      queryClient.invalidateQueries({ queryKey: ["pr-detail", id] });
    },
    onError: (err) => addToast(err.message, "error"),
  });

  const fixMutation = useMutation({
    mutationFn: ({ findingId, alternative }) =>
      apiRequest(`/pull-requests/findings/${findingId}/fix-preview`, {
        method: "POST",
        body: JSON.stringify({ alternative }),
      }),
    onSuccess: (res) => setPatchPreview(res),
    onError: (err) => addToast(err.message, "error"),
  });

  if (isLoading) {
    return (
      <AppShell title="Pull Request Details">
        <LoadingSpinner label="Loading pull request diff and review telemetry..." />
      </AppShell>
    );
  }

  const pr = data?.pull_request || {};
  const reviews = data?.reviews || [];
  const findings = data?.findings || [];
  const changedFiles = data?.changed_files || [];
  const prediction = data?.prediction;

  return (
    <AppShell
      title={`PR #${pr.number}: ${pr.title}`}
      subtitle={`${pr.repository_full_name} · ${pr.head_branch} → ${pr.base_branch}`}
      actions={
        <div className="flex gap-2">
          {reviews[0] && (
            <Link href={`/reviews/${reviews[0].id}`}>
              <Button variant="secondary" size="sm">
                Code Review Viewer
              </Button>
            </Link>
          )}
          <Button size="sm" onClick={() => reviewMutation.mutate()} disabled={reviewMutation.isPending}>
            <Play className="h-3.5 w-3.5" />
            {reviewMutation.isPending ? "Analyzing..." : "Run AI Review"}
          </Button>
        </div>
      }
    >
      {reviews[0] && (
        <Card className="space-y-2 border-indigo-500/30">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-indigo-400" />
              <span className="text-sm font-semibold">Latest Review ({reviews[0].model_used})</span>
            </div>
            <div className="flex items-center gap-2">
              <Badge tone={reviews[0].quality_gate_status === "failed" ? "critical" : "success"}>
                Gate: {reviews[0].quality_gate_status}
              </Badge>
              <Badge tone="neutral">{reviews[0].duration_ms} ms</Badge>
            </div>
          </div>
          <p className="text-xs text-zinc-300">{reviews[0].summary}</p>
        </Card>
      )}

      {prediction && (
        <Card className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">Explainable Bug & Regression Risk ({prediction.pr_risk_score}/100)</h2>
            <Badge tone="accent">Regression likelihood: {Math.round(prediction.regression_likelihood * 100)}%</Badge>
          </div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-2">
            {(prediction.contributing_factors || []).map((f) => (
              <div key={f.factor} className="p-2.5 rounded-lg border border-border bg-background">
                <p className="text-[11px] text-zinc-400">{f.factor}</p>
                <p className="text-sm font-semibold mt-0.5">+{f.contribution} pts</p>
                <p className="text-[10px] text-zinc-500">Weight {f.weight}</p>
              </div>
            ))}
          </div>
        </Card>
      )}

      <Card className="space-y-4">
        <h2 className="text-sm font-semibold">Findings ({findings.length})</h2>
        {findings.length === 0 ? (
          <p className="text-xs text-zinc-400">No findings recorded yet. Click &quot;Run AI Review&quot; to analyze this PR.</p>
        ) : (
          <div className="space-y-4">
            {findings.map((f) => (
              <div key={f.id} className="rounded-xl border border-border bg-background p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <SeverityBadge severity={f.severity} />
                    <span className="text-sm font-semibold">{f.title}</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Badge tone={f.source_type === "static_analysis" ? "success" : "accent"}>
                      {f.source_type === "static_analysis" ? "Confirmed Static" : "AI Hypothesis"}
                    </Badge>
                    <Badge tone={f.evidence_verified ? "success" : "medium"}>
                      {f.evidence_verified ? "Diff Verified" : "Context Anchored"}
                    </Badge>
                    <Badge tone="neutral">{f.status}</Badge>
                  </div>
                </div>

                <p className="text-xs font-mono text-indigo-300">
                  {f.file_path}:{f.line_start}-{f.line_end} (confidence {Math.round(f.confidence * 100)}%)
                </p>
                <p className="text-xs text-zinc-300">{f.description}</p>

                {f.code_evidence && (
                  <pre className="rounded-lg bg-zinc-950 border border-border p-3 text-[11px] font-mono text-zinc-200 overflow-x-auto">
                    {f.code_evidence}
                  </pre>
                )}

                {f.suggested_fix && (
                  <div className="rounded-lg bg-emerald-950/20 border border-emerald-800/40 p-3 text-xs text-emerald-200">
                    <span className="font-semibold block mb-1">Suggested Fix:</span>
                    <pre className="font-mono text-[11px] overflow-x-auto">{f.suggested_fix}</pre>
                  </div>
                )}

                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => feedbackMutation.mutate({ findingId: f.id, verdict: "accepted" })}
                  >
                    <ThumbsUp className="h-3.5 w-3.5 text-emerald-400" /> Accept
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => feedbackMutation.mutate({ findingId: f.id, verdict: "fixed" })}
                  >
                    <Check className="h-3.5 w-3.5 text-sky-400" /> Mark Fixed
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => feedbackMutation.mutate({ findingId: f.id, verdict: "false_positive" })}
                  >
                    <ThumbsDown className="h-3.5 w-3.5 text-amber-400" /> False Positive
                  </Button>
                  <Button
                    size="sm"
                    onClick={() => fixMutation.mutate({ findingId: f.id, alternative: false })}
                  >
                    <Wrench className="h-3.5 w-3.5" /> AI Fix Assistant
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      {patchPreview && (
        <Card className="space-y-3 border-emerald-500/40">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold">AI Fix Assistant Preview — {patchPreview.file_path}</h3>
            <div className="flex gap-2">
              <Button
                size="sm"
                variant="secondary"
                onClick={() => {
                  navigator.clipboard?.writeText(patchPreview.fixed_code);
                  setCopiedPatch(true);
                  setTimeout(() => setCopiedPatch(false), 2000);
                }}
              >
                {copiedPatch ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                {copiedPatch ? "Copied" : "Copy Fix"}
              </Button>
              <Button size="sm" variant="ghost" onClick={() => setPatchPreview(null)}>
                Close
              </Button>
            </div>
          </div>
          <p className="text-xs text-zinc-400">{patchPreview.explanation} (Never auto-pushed without approval)</p>
          <div className="grid md:grid-cols-2 gap-3">
            <div>
              <p className="text-[11px] text-red-400 mb-1">Original</p>
              <pre className="p-3 rounded-lg bg-zinc-950 border border-red-900/40 text-[11px] font-mono overflow-x-auto">
                {patchPreview.original_code}
              </pre>
            </div>
            <div>
              <p className="text-[11px] text-emerald-400 mb-1">Proposed Fix</p>
              <pre className="p-3 rounded-lg bg-zinc-950 border border-emerald-900/40 text-[11px] font-mono overflow-x-auto">
                {patchPreview.fixed_code}
              </pre>
            </div>
          </div>
        </Card>
      )}

      <Card className="space-y-3">
        <h2 className="text-sm font-semibold">Changed Files ({changedFiles.length})</h2>
        {changedFiles.map((cf) => (
          <details key={cf.id} className="rounded-lg border border-border bg-background p-3" open>
            <summary className="cursor-pointer text-xs font-mono flex items-center justify-between">
              <span>{cf.filename}</span>
              <span className="text-zinc-400">
                +{cf.additions} / -{cf.deletions}
              </span>
            </summary>
            {cf.patch && (
              <pre className="mt-3 p-3 rounded-lg bg-zinc-950 text-[11px] font-mono overflow-x-auto code-scroll">
                {cf.patch}
              </pre>
            )}
          </details>
        ))}
      </Card>
    </AppShell>
  );
}
