"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { ScrollText } from "lucide-react";
import AppShell from "@/components/layout/AppShell";
import { Badge, Card, EmptyState, LoadingSpinner } from "@/components/ui/Primitives";
import { apiRequest } from "@/lib/apiClient";
import { useAuth } from "@/contexts/AuthContext";

export default function AuditLogsPage() {
  const { activeOrgId } = useAuth();

  const { data, isLoading } = useQuery({
    queryKey: ["audit-logs", activeOrgId],
    queryFn: () => apiRequest("/analytics/audit-logs?limit=100"),
    enabled: !!activeOrgId,
  });

  const items = data?.items || [];

  return (
    <AppShell
      title="Audit Logs"
      subtitle="Immutable organization trail for authentication, repository syncs, policy edits, and reviews"
    >
      {isLoading ? (
        <LoadingSpinner />
      ) : items.length === 0 ? (
        <EmptyState
          icon={ScrollText}
          title="No audit events yet"
          description="Security and administrative actions inside this organization are recorded automatically."
        />
      ) : (
        <Card className="p-0 overflow-hidden">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-border bg-elevated/60 text-zinc-400">
              <tr>
                <th className="p-3">Action</th>
                <th className="p-3">Resource</th>
                <th className="p-3">IP Address</th>
                <th className="p-3">Metadata</th>
                <th className="p-3">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {items.map((log) => (
                <tr key={log.id}>
                  <td className="p-3">
                    <Badge tone="accent">{log.action}</Badge>
                  </td>
                  <td className="p-3 font-mono">{log.resource_type}</td>
                  <td className="p-3 text-zinc-400">{log.ip_address || "internal"}</td>
                  <td className="p-3 font-mono text-[11px] text-zinc-400">{JSON.stringify(log.metadata)}</td>
                  <td className="p-3 text-zinc-400">{new Date(log.created_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </AppShell>
  );
}
