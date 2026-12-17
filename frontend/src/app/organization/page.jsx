"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, Trash2, UserPlus, Users } from "lucide-react";
import AppShell from "@/components/layout/AppShell";
import { Badge, Button, Card, Input, LoadingSpinner, Select } from "@/components/ui/Primitives";
import { apiRequest } from "@/lib/apiClient";
import { useAuth } from "@/contexts/AuthContext";

export default function OrganizationManagementPage() {
  const { activeOrg, activeOrgId, addToast, refreshSession } = useAuth();
  const queryClient = useQueryClient();
  const [newOrgName, setNewOrgName] = useState("");
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState("developer");
  const [teamName, setTeamName] = useState("");

  const { data: members = [], isLoading: loadingMembers } = useQuery({
    queryKey: ["org-members", activeOrgId],
    queryFn: () => apiRequest("/organizations/members"),
    enabled: !!activeOrgId,
  });

  const { data: teams = [] } = useQuery({
    queryKey: ["org-teams", activeOrgId],
    queryFn: () => apiRequest("/organizations/teams"),
    enabled: !!activeOrgId,
  });

  const createOrgMutation = useMutation({
    mutationFn: (name) =>
      apiRequest("/organizations", { method: "POST", body: JSON.stringify({ name }) }),
    onSuccess: async () => {
      addToast("Organization created", "success");
      setNewOrgName("");
      await refreshSession();
    },
    onError: (err) => addToast(err.message, "error"),
  });

  const inviteMutation = useMutation({
    mutationFn: () =>
      apiRequest("/organizations/members", {
        method: "POST",
        body: JSON.stringify({ email: inviteEmail, role: inviteRole }),
      }),
    onSuccess: () => {
      addToast("Member added to organization", "success");
      setInviteEmail("");
      queryClient.invalidateQueries({ queryKey: ["org-members"] });
    },
    onError: (err) => addToast(err.message, "error"),
  });

  const roleMutation = useMutation({
    mutationFn: ({ memberId, role }) =>
      apiRequest(`/organizations/members/${memberId}`, {
        method: "PATCH",
        body: JSON.stringify({ role }),
      }),
    onSuccess: () => {
      addToast("Member role updated", "success");
      queryClient.invalidateQueries({ queryKey: ["org-members"] });
    },
    onError: (err) => addToast(err.message, "error"),
  });

  const removeMutation = useMutation({
    mutationFn: (memberId) =>
      apiRequest(`/organizations/members/${memberId}`, { method: "DELETE" }),
    onSuccess: () => {
      addToast("Member removed", "info");
      queryClient.invalidateQueries({ queryKey: ["org-members"] });
    },
    onError: (err) => addToast(err.message, "error"),
  });

  const teamMutation = useMutation({
    mutationFn: (name) =>
      apiRequest("/organizations/teams", {
        method: "POST",
        body: JSON.stringify({ name }),
      }),
    onSuccess: () => {
      addToast("Team created", "success");
      setTeamName("");
      queryClient.invalidateQueries({ queryKey: ["org-teams"] });
    },
    onError: (err) => addToast(err.message, "error"),
  });

  return (
    <AppShell
      title="Organization & RBAC Management"
      subtitle={`Active workspace: ${activeOrg?.name || ""} (Your role: ${activeOrg?.role || "viewer"})`}
    >
      <div className="grid lg:grid-cols-2 gap-6">
        <Card className="space-y-4">
          <div className="flex items-center gap-2">
            <UserPlus className="h-4 w-4 text-indigo-400" />
            <h2 className="text-sm font-semibold">Add Organization Member</h2>
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              inviteMutation.mutate();
            }}
            className="flex flex-wrap gap-2"
          >
            <Input
              type="email"
              placeholder="Registered user email"
              value={inviteEmail}
              onChange={(e) => setInviteEmail(e.target.value)}
              className="flex-1 min-w-[200px]"
              required
            />
            <Select value={inviteRole} onChange={(e) => setInviteRole(e.target.value)}>
              <option value="viewer">Viewer</option>
              <option value="developer">Developer</option>
              <option value="admin">Admin</option>
              <option value="owner">Owner</option>
            </Select>
            <Button type="submit" disabled={inviteMutation.isPending}>
              Add Member
            </Button>
          </form>
        </Card>

        <Card className="space-y-4">
          <div className="flex items-center gap-2">
            <Building2 className="h-4 w-4 text-emerald-400" />
            <h2 className="text-sm font-semibold">Create New Organization</h2>
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (newOrgName.trim()) createOrgMutation.mutate(newOrgName.trim());
            }}
            className="flex gap-2"
          >
            <Input
              placeholder="New organization name"
              value={newOrgName}
              onChange={(e) => setNewOrgName(e.target.value)}
              required
            />
            <Button type="submit" variant="secondary" disabled={createOrgMutation.isPending}>
              Create
            </Button>
          </form>
        </Card>
      </div>

      <Card className="space-y-4">
        <h2 className="text-sm font-semibold">Members ({members.length})</h2>
        {loadingMembers ? (
          <LoadingSpinner />
        ) : (
          <div className="divide-y divide-border">
            {members.map((m) => (
              <div key={m.id} className="py-3 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="text-sm font-medium">{m.full_name}</p>
                  <p className="text-xs text-zinc-400">{m.email}</p>
                </div>
                <div className="flex items-center gap-2">
                  <Select
                    value={m.role}
                    onChange={(e) => roleMutation.mutate({ memberId: m.id, role: e.target.value })}
                  >
                    <option value="viewer">Viewer</option>
                    <option value="developer">Developer</option>
                    <option value="admin">Admin</option>
                    <option value="owner">Owner</option>
                  </Select>
                  <Button size="sm" variant="ghost" onClick={() => removeMutation.mutate(m.id)}>
                    <Trash2 className="h-3.5 w-3.5 text-red-400" />
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      <Card className="space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Users className="h-4 w-4 text-sky-400" />
            <h2 className="text-sm font-semibold">Engineering Teams ({teams.length})</h2>
          </div>
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (teamName.trim()) teamMutation.mutate(teamName.trim());
          }}
          className="flex gap-2 max-w-md"
        >
          <Input placeholder="New team name" value={teamName} onChange={(e) => setTeamName(e.target.value)} required />
          <Button type="submit" size="sm">
            Create Team
          </Button>
        </form>
        <div className="flex flex-wrap gap-2">
          {teams.map((t) => (
            <Badge key={t.id} tone="accent">
              {t.name}
            </Badge>
          ))}
        </div>
      </Card>
    </AppShell>
  );
}
