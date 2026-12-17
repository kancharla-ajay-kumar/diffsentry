"use client";

import React, { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import AppShell from "@/components/layout/AppShell";
import { Badge, Button, Card, Input } from "@/components/ui/Primitives";
import { apiRequest } from "@/lib/apiClient";
import { useAuth } from "@/contexts/AuthContext";

export default function UserProfilePage() {
  const { user, refreshSession, addToast } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name || "");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");

  const profileMutation = useMutation({
    mutationFn: () =>
      apiRequest("/auth/me", {
        method: "PATCH",
        body: JSON.stringify({ full_name: fullName }),
      }),
    onSuccess: async () => {
      addToast("Profile updated", "success");
      await refreshSession();
    },
    onError: (err) => addToast(err.message, "error"),
  });

  const passwordMutation = useMutation({
    mutationFn: () =>
      apiRequest("/auth/change-password", {
        method: "POST",
        body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
      }),
    onSuccess: () => {
      addToast("Password updated successfully", "success");
      setCurrentPassword("");
      setNewPassword("");
    },
    onError: (err) => addToast(err.message, "error"),
  });

  return (
    <AppShell title="User Profile" subtitle="Manage personal identity, GitHub link status, and credentials">
      <div className="grid lg:grid-cols-2 gap-6">
        <Card className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">Profile Details</h2>
            {user?.github_username && <Badge tone="success">GitHub @{user.github_username}</Badge>}
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              profileMutation.mutate();
            }}
            className="space-y-3"
          >
            <div>
              <label className="text-xs text-zinc-400 block mb-1">Email</label>
              <Input value={user?.email || ""} disabled />
            </div>
            <div>
              <label className="text-xs text-zinc-400 block mb-1">Full Name</label>
              <Input value={fullName} onChange={(e) => setFullName(e.target.value)} required />
            </div>
            <Button type="submit" disabled={profileMutation.isPending}>
              Save Profile
            </Button>
          </form>
        </Card>

        <Card className="space-y-4">
          <h2 className="text-sm font-semibold">Change Password</h2>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              passwordMutation.mutate();
            }}
            className="space-y-3"
          >
            <Input
              type="password"
              placeholder="Current password"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              required
            />
            <Input
              type="password"
              placeholder="New password (min 8 chars)"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              minLength={8}
              required
            />
            <Button type="submit" variant="secondary" disabled={passwordMutation.isPending}>
              Update Password
            </Button>
          </form>
        </Card>
      </div>
    </AppShell>
  );
}
