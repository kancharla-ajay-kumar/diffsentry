"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ShieldCheck } from "lucide-react";
import AppShell from "@/components/layout/AppShell";
import { Badge, Button, Card, Input, LoadingSpinner } from "@/components/ui/Primitives";
import { apiRequest } from "@/lib/apiClient";
import { useAuth } from "@/contexts/AuthContext";

export default function SettingsPage() {
  const { activeOrgId, addToast, theme, toggleTheme } = useAuth();
  const queryClient = useQueryClient();
  const [policyName, setPolicyName] = useState("");
  const [maxRisk, setMaxRisk] = useState(75);
  const [blockCritical, setBlockCritical] = useState(true);
  const [blockHighSec, setBlockHighSec] = useState(true);

  const { data: policiesData, isLoading } = useQuery({
    queryKey: ["quality-policies", activeOrgId],
    queryFn: () => apiRequest("/analytics/policies"),
    enabled: !!activeOrgId,
  });

  const createPolicy = useMutation({
    mutationFn: () =>
      apiRequest("/analytics/policies", {
        method: "POST",
        body: JSON.stringify({
          name: policyName,
          is_enabled: true,
          block_on_critical: blockCritical,
          block_on_high_security: blockHighSec,
          max_risk_score: Number(maxRisk),
          rerun_on_push: true,
        }),
      }),
    onSuccess: () => {
      addToast("Quality gate policy created", "success");
      setPolicyName("");
      queryClient.invalidateQueries({ queryKey: ["quality-policies"] });
    },
    onError: (err) => addToast(err.message, "error"),
  });

  const togglePolicy = useMutation({
    mutationFn: (p) =>
      apiRequest(`/analytics/policies/${p.id}`, {
        method: "PATCH",
        body: JSON.stringify({ ...p, is_enabled: !p.is_enabled }),
      }),
    onSuccess: () => {
      addToast("Policy updated", "info");
      queryClient.invalidateQueries({ queryKey: ["quality-policies"] });
    },
    onError: (err) => addToast(err.message, "error"),
  });

  const policies = policiesData?.items || [];

  return (
    <AppShell title="Settings & Autonomous Quality Gates" subtitle="Configure merge policies, theme preferences, and enforcement thresholds">
      <Card className="flex items-center justify-between">
        <div>
          <h2 className="text-sm font-semibold">Interface Theme</h2>
          <p className="text-xs text-zinc-400">Active theme: {theme}</p>
        </div>
        <Button variant="secondary" onClick={toggleTheme}>
          Switch to {theme === "dark" ? "Light" : "Dark"} Mode
        </Button>
      </Card>

      <Card className="space-y-4">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-indigo-400" />
          <h2 className="text-sm font-semibold">Create Autonomous Quality Gate Policy</h2>
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (policyName.trim()) createPolicy.mutate();
          }}
          className="grid md:grid-cols-2 gap-3"
        >
          <Input
            placeholder="Policy name (e.g. Strict Production Merge Gate)"
            value={policyName}
            onChange={(e) => setPolicyName(e.target.value)}
            required
          />
          <Input
            type="number"
            min={10}
            max={100}
            value={maxRisk}
            onChange={(e) => setMaxRisk(e.target.value)}
            placeholder="Max allowed risk score"
          />
          <label className="flex items-center gap-2 text-xs text-zinc-300">
            <input type="checkbox" checked={blockCritical} onChange={(e) => setBlockCritical(e.target.checked)} />
            Block merge on critical findings
          </label>
          <label className="flex items-center gap-2 text-xs text-zinc-300">
            <input type="checkbox" checked={blockHighSec} onChange={(e) => setBlockHighSec(e.target.checked)} />
            Block merge on high/critical security vulnerabilities
          </label>
          <div>
            <Button type="submit" disabled={createPolicy.isPending}>
              Save Policy
            </Button>
          </div>
        </form>
      </Card>

      <Card className="space-y-3">
        <h2 className="text-sm font-semibold">Active Quality Gate Policies</h2>
        {isLoading ? (
          <LoadingSpinner />
        ) : (
          <div className="divide-y divide-border">
            {policies.map((p) => (
              <div key={p.id} className="py-3 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="text-sm font-medium">{p.name}</p>
                  <p className="text-xs text-zinc-400">
                    Max Risk: {p.max_risk_score} · Block Critical: {p.block_on_critical ? "Yes" : "No"} · Block High Security:{" "}
                    {p.block_on_high_security ? "Yes" : "No"}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge tone={p.is_enabled ? "success" : "neutral"}>{p.is_enabled ? "Enabled" : "Disabled"}</Badge>
                  <Button size="sm" variant="secondary" onClick={() => togglePolicy.mutate(p)}>
                    {p.is_enabled ? "Disable" : "Enable"}
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </AppShell>
  );
}
