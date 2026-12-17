"use client";

import React, { useState } from "react";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import AppShell from "@/components/layout/AppShell";
import { Badge, Card, LoadingSpinner, SeverityBadge } from "@/components/ui/Primitives";
import { apiRequest } from "@/lib/apiClient";

export default function CodeReviewViewerPage() {
  const { id } = useParams();
  const [selectedFile, setSelectedFile] = useState(null);

  const { data, isLoading } = useQuery({
    queryKey: ["review-viewer", id],
    queryFn: () => apiRequest(`/pull-requests/reviews/${id}`),
    enabled: !!id,
  });

  if (isLoading) {
    return (
      <AppShell title="Code Review Viewer">
        <LoadingSpinner label="Loading diff & inline findings..." />
      </AppShell>
    );
  }

  const review = data?.review || {};
  const files = data?.changed_files || [];
  const findings = data?.findings || [];
  const activeFile = selectedFile || files[0]?.filename || null;
  const activeFileObj = files.find((f) => f.filename === activeFile);
  const fileFindings = findings.filter((f) => f.file_path === activeFile);

  return (
    <AppShell
      title={`Code Review Viewer — ${data?.pull_request?.title || "Review"}`}
      subtitle={`Model: ${review.model_used || "N/A"} · Quality Gate: ${review.quality_gate_status}`}
    >
      <div className="grid lg:grid-cols-12 gap-5">
        <Card className="lg:col-span-3 space-y-2 h-fit">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">Changed Files</h2>
          {files.map((f) => {
            const count = findings.filter((fn) => fn.file_path === f.filename).length;
            return (
              <button
                key={f.id}
                onClick={() => setSelectedFile(f.filename)}
                className={`w-full text-left px-3 py-2 rounded-lg text-xs font-mono flex items-center justify-between ${
                  activeFile === f.filename ? "bg-accent/20 text-indigo-300 border border-accent/30" : "hover:bg-elevated text-zinc-300"
                }`}
              >
                <span className="truncate">{f.filename}</span>
                {count > 0 && <Badge tone="critical">{count}</Badge>}
              </button>
            );
          })}
        </Card>

        <div className="lg:col-span-9 space-y-4">
          <Card>
            <h3 className="text-sm font-semibold mb-2">Diff — {activeFile || "No file selected"}</h3>
            <pre className="p-4 rounded-lg bg-zinc-950 border border-border text-xs font-mono overflow-x-auto code-scroll">
              {activeFileObj?.patch || "No unified diff patch recorded for this file."}
            </pre>
          </Card>

          <Card className="space-y-3">
            <h3 className="text-sm font-semibold">Findings in {activeFile} ({fileFindings.length})</h3>
            {fileFindings.length === 0 ? (
              <p className="text-xs text-zinc-400">No findings flagged in this file.</p>
            ) : (
              fileFindings.map((fn) => (
                <div key={fn.id} className="p-3 rounded-lg border border-border bg-background space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-medium">{fn.title}</span>
                    <SeverityBadge severity={fn.severity} />
                  </div>
                  <p className="text-xs text-zinc-400">
                    Line {fn.line_start}-{fn.line_end} · {fn.explanation}
                  </p>
                </div>
              ))
            )}
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
