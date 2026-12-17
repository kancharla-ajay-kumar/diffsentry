"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Copy, Download, FlaskConical, Play } from "lucide-react";
import AppShell from "@/components/layout/AppShell";
import { Badge, Button, Card, EmptyState, Input, LoadingSpinner, Select } from "@/components/ui/Primitives";
import { apiRequest } from "@/lib/apiClient";
import { useAuth } from "@/contexts/AuthContext";

export default function TestGenerationPage() {
  const { activeOrgId, addToast } = useAuth();
  const queryClient = useQueryClient();
  const [repoId, setRepoId] = useState("");
  const [targetFile, setTargetFile] = useState("app/billing.py");
  const [testType, setTestType] = useState("unit");
  const [sourceCode, setSourceCode] = useState(
    "def calculate_discount(amount, pct):\n    if amount < 0 or pct < 0:\n        raise ValueError('Invalid')\n    return round(amount * (1 - pct / 100), 2)\n"
  );
  const [copiedId, setCopiedId] = useState(null);

  const { data: reposData } = useQuery({
    queryKey: ["repositories", activeOrgId],
    queryFn: () => apiRequest("/repositories?page=1&page_size=50"),
    enabled: !!activeOrgId,
  });

  const activeRepoId = repoId || reposData?.items?.[0]?.id || "";

  const { data: testsData, isLoading } = useQuery({
    queryKey: ["generated-tests", activeOrgId, activeRepoId],
    queryFn: () => apiRequest(`/tests${activeRepoId ? `?repository_id=${activeRepoId}` : ""}`),
    enabled: !!activeOrgId,
  });

  const { data: gapsData } = useQuery({
    queryKey: ["coverage-gaps", activeRepoId],
    queryFn: () => apiRequest(`/tests/coverage-gaps?repository_id=${activeRepoId}`),
    enabled: !!activeRepoId,
  });

  const generateMutation = useMutation({
    mutationFn: () =>
      apiRequest("/tests/generate", {
        method: "POST",
        body: JSON.stringify({
          repository_id: activeRepoId,
          target_file: targetFile,
          source_code: sourceCode,
          test_type: testType,
        }),
      }),
    onSuccess: () => {
      addToast("Test suite generated", "success");
      queryClient.invalidateQueries({ queryKey: ["generated-tests"] });
    },
    onError: (err) => addToast(err.message, "error"),
  });

  const execMutation = useMutation({
    mutationFn: (testId) => apiRequest(`/tests/${testId}/execute`, { method: "POST" }),
    onSuccess: (res) => {
      addToast(`Test run finished: ${res.execution_status}`, "info");
      queryClient.invalidateQueries({ queryKey: ["generated-tests"] });
    },
    onError: (err) => addToast(err.message, "error"),
  });

  const tests = testsData?.items || [];
  const gaps = gapsData?.gaps || [];

  const downloadTest = (t) => {
    const ext = t.framework === "jest" ? "test.js" : "test_generated.py";
    const blob = new Blob([t.test_code], { type: "text/plain" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = ext;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <AppShell
      title="AI Test Generation"
      subtitle="Generate unit, negative, and regression suites with coverage gap detection and isolated execution"
    >
      <Card className="space-y-4">
        <h2 className="text-sm font-semibold">Synthesize New Test Suite</h2>
        <div className="grid md:grid-cols-3 gap-3">
          <Select value={activeRepoId} onChange={(e) => setRepoId(e.target.value)}>
            <option value="">Select repository...</option>
            {(reposData?.items || []).map((r) => (
              <option key={r.id} value={r.id}>
                {r.full_name}
              </option>
            ))}
          </Select>
          <Input value={targetFile} onChange={(e) => setTargetFile(e.target.value)} placeholder="Target file path" />
          <Select value={testType} onChange={(e) => setTestType(e.target.value)}>
            <option value="unit">Unit Tests</option>
            <option value="integration">Integration Tests</option>
            <option value="edge_case">Edge Cases</option>
            <option value="negative">Negative Tests</option>
            <option value="regression">Regression Tests</option>
          </Select>
        </div>
        <textarea
          rows={5}
          className="w-full rounded-lg border border-border bg-zinc-950 p-3 text-xs font-mono text-zinc-200"
          value={sourceCode}
          onChange={(e) => setSourceCode(e.target.value)}
        />
        <Button onClick={() => generateMutation.mutate()} disabled={!activeRepoId || generateMutation.isPending}>
          <FlaskConical className="h-4 w-4" />
          {generateMutation.isPending ? "Generating..." : "Generate Tests"}
        </Button>
      </Card>

      {gaps.length > 0 && (
        <Card className="space-y-3">
          <h2 className="text-sm font-semibold">Prioritized Coverage Gaps ({gaps.length})</h2>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-2">
            {gaps.slice(0, 6).map((g) => (
              <div key={g.file_path} className="p-3 rounded-lg border border-border bg-background text-xs">
                <p className="font-mono truncate">{g.file_path}</p>
                <div className="flex items-center justify-between mt-1.5">
                  <span className="text-zinc-400">Complexity {g.complexity_score}</span>
                  <Badge tone={g.priority === "critical" ? "critical" : "medium"}>{g.priority}</Badge>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {isLoading ? (
        <LoadingSpinner />
      ) : tests.length === 0 ? (
        <EmptyState
          icon={FlaskConical}
          title="No generated tests yet"
          description="Select a repository and source file above to generate runnable test suites."
        />
      ) : (
        <div className="space-y-4">
          {tests.map((t) => (
            <Card key={t.id} className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="text-sm font-semibold">{t.title}</h3>
                  <p className="text-xs text-zinc-400">
                    {t.target_file} · {t.framework} · {t.coverage_notes}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge tone="accent">{t.priority} priority</Badge>
                  <Badge tone={t.execution_status === "passed" ? "success" : "neutral"}>{t.execution_status}</Badge>
                </div>
              </div>
              <pre className="p-3 rounded-lg bg-zinc-950 border border-border text-xs font-mono overflow-x-auto">
                {t.test_code}
              </pre>
              {t.execution_output && (
                <div className="p-2.5 rounded-lg bg-background border border-border text-xs text-zinc-300">
                  {t.execution_output}
                </div>
              )}
              <div className="flex flex-wrap gap-2">
                <Button size="sm" onClick={() => execMutation.mutate(t.id)} disabled={execMutation.isPending}>
                  <Play className="h-3.5 w-3.5" /> Verify / Run Isolated
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => {
                    navigator.clipboard?.writeText(t.test_code);
                    setCopiedId(t.id);
                    setTimeout(() => setCopiedId(null), 2000);
                  }}
                >
                  {copiedId === t.id ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                  {copiedId === t.id ? "Copied" : "Copy"}
                </Button>
                <Button size="sm" variant="secondary" onClick={() => downloadTest(t)}>
                  <Download className="h-3.5 w-3.5" /> Export File
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}
    </AppShell>
  );
}
