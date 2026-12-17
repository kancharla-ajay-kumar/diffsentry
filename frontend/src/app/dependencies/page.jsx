"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Download, PackageSearch } from "lucide-react";
import AppShell from "@/components/layout/AppShell";
import { Badge, Button, Card, EmptyState, LoadingSpinner, Select } from "@/components/ui/Primitives";
import { apiRequest } from "@/lib/apiClient";
import { useAuth } from "@/contexts/AuthContext";

export default function DependencyIntelligencePage() {
  const { activeOrgId } = useAuth();
  const [repoId, setRepoId] = useState("");

  const { data: reposData } = useQuery({
    queryKey: ["repositories", activeOrgId],
    queryFn: () => apiRequest("/repositories?page=1&page_size=50"),
    enabled: !!activeOrgId,
  });

  const activeRepoId = repoId || reposData?.items?.[0]?.id || "";

  const { data, isLoading } = useQuery({
    queryKey: ["repo-dependencies", activeRepoId],
    queryFn: () => apiRequest(`/repositories/${activeRepoId}/dependencies`),
    enabled: !!activeRepoId,
  });

  const deps = data?.dependencies || [];
  const sbom = data?.sbom;

  const exportSbom = () => {
    if (!sbom) return;
    const blob = new Blob([JSON.stringify(sbom, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "diffsentry-sbom.cdx.json";
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <AppShell
      title="Dependency & Supply-Chain Intelligence"
      subtitle="OSV.dev CVE matching, ecosystem manifest discovery, and CycloneDX 1.5 SBOM export"
      actions={
        sbom && (
          <Button size="sm" variant="secondary" onClick={exportSbom}>
            <Download className="h-3.5 w-3.5" /> Export CycloneDX SBOM
          </Button>
        )
      }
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
      ) : deps.length === 0 ? (
        <EmptyState
          icon={PackageSearch}
          title="No dependencies scanned yet"
          description="Sync a repository containing requirements.txt or package.json to run OSV CVE detection and SBOM generation."
        />
      ) : (
        <Card className="p-0 overflow-hidden">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-border bg-elevated/60 text-zinc-400">
              <tr>
                <th className="p-3">Package</th>
                <th className="p-3">Ecosystem</th>
                <th className="p-3">Version</th>
                <th className="p-3">Manifest</th>
                <th className="p-3">OSV Advisories</th>
                <th className="p-3">Risk</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {deps.map((d) => (
                <tr key={d.id}>
                  <td className="p-3 font-mono font-medium">{d.package_name}</td>
                  <td className="p-3">{d.ecosystem}</td>
                  <td className="p-3 font-mono">{d.current_version}</td>
                  <td className="p-3 text-zinc-400">{d.manifest_path}</td>
                  <td className="p-3">{d.vulnerabilities?.length || 0} CVE(s)</td>
                  <td className="p-3">
                    <Badge tone={d.risk_level === "critical" ? "critical" : d.risk_level === "high" ? "high" : "success"}>
                      {d.risk_level}
                    </Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </AppShell>
  );
}
