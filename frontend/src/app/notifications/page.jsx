"use client";

import React from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, Check } from "lucide-react";
import AppShell from "@/components/layout/AppShell";
import { Badge, Button, Card, EmptyState, LoadingSpinner } from "@/components/ui/Primitives";
import { apiRequest } from "@/lib/apiClient";
import { useAuth } from "@/contexts/AuthContext";

export default function NotificationsPage() {
  const { activeOrgId } = useAuth();
  const queryClient = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ["notifications", activeOrgId],
    queryFn: () => apiRequest("/analytics/notifications"),
    enabled: !!activeOrgId,
  });

  const readMutation = useMutation({
    mutationFn: (id) => apiRequest(`/analytics/notifications/${id}/read`, { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["notifications"] }),
  });

  const items = data?.items || [];

  return (
    <AppShell
      title="Notifications"
      subtitle={`${data?.unread_count ?? 0} unread alerts across reviews, security scans, and quality gates`}
    >
      {isLoading ? (
        <LoadingSpinner />
      ) : items.length === 0 ? (
        <EmptyState
          icon={Bell}
          title="All caught up"
          description="Notifications appear here when PR reviews finish or quality gates trigger."
        />
      ) : (
        <div className="space-y-3">
          {items.map((n) => (
            <Card key={n.id} className="flex flex-wrap items-center justify-between gap-4">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <Badge tone={n.level === "danger" ? "critical" : n.level === "warning" ? "medium" : "success"}>
                    {n.level}
                  </Badge>
                  <span className="text-sm font-semibold">{n.title}</span>
                  {!n.is_read && <Badge tone="accent">Unread</Badge>}
                </div>
                <p className="text-xs text-zinc-400">{n.message}</p>
              </div>
              <div className="flex items-center gap-2">
                {n.link && (
                  <Link href={n.link}>
                    <Button size="sm" variant="secondary">
                      Open
                    </Button>
                  </Link>
                )}
                {!n.is_read && (
                  <Button size="sm" variant="ghost" onClick={() => readMutation.mutate(n.id)}>
                    <Check className="h-3.5 w-3.5" /> Mark read
                  </Button>
                )}
              </div>
            </Card>
          ))}
        </div>
      )}
    </AppShell>
  );
}
