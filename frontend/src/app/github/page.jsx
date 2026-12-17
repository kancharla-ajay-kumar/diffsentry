"use client";

import React, { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, ExternalLink, Github, KeyRound, RefreshCw } from "lucide-react";
import AppShell from "@/components/layout/AppShell";
import { Badge, Button, Card, Input, LoadingSpinner } from "@/components/ui/Primitives";
import { apiRequest } from "@/lib/apiClient";
import { useAuth } from "@/contexts/AuthContext";

export default function GitHubAuthPage() {
  const { user, addToast } = useAuth();
  const queryClient = useQueryClient();
  const [accountLogin, setAccountLogin] = useState("");
  const [accessToken, setAccessToken] = useState("");

  const { data: oauthInfo } = useQuery({
    queryKey: ["github-oauth-url"],
    queryFn: () => apiRequest("/auth/github/url?redirect_to=/github"),
  });

  const { data: connections = [], isLoading } = useQuery({
    queryKey: ["github-connections"],
    queryFn: () => apiRequest("/repositories/connections"),
  });

  const { data: remoteRepos, refetch: fetchRemote, isFetching: fetchingRemote } = useQuery({
    queryKey: ["github-remote-repos"],
    queryFn: () => apiRequest("/repositories/github/remote"),
    enabled: false,
  });

  const connectMutation = useMutation({
    mutationFn: (payload) =>
      apiRequest("/repositories/connections", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      addToast("GitHub connection encrypted and saved", "success");
      setAccountLogin("");
      setAccessToken("");
      queryClient.invalidateQueries({ queryKey: ["github-connections"] });
    },
    onError: (err) => addToast(err.message, "error"),
  });

  const importMutation = useMutation({
    mutationFn: (fullName) =>
      apiRequest("/repositories/import", {
        method: "POST",
        body: JSON.stringify({ full_name: fullName, sync_immediately: true }),
      }),
    onSuccess: (res) => {
      addToast(`Imported ${res.full_name}`, "success");
      queryClient.invalidateQueries({ queryKey: ["repositories"] });
    },
    onError: (err) => addToast(err.message, "error"),
  });

  return (
    <AppShell
      title="GitHub Authorization"
      subtitle="Connect OAuth or scoped Personal Access Tokens to authorize repository access"
    >
      <div className="grid lg:grid-cols-2 gap-6">
        <Card className="space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <Github className="h-5 w-5 text-indigo-400" />
              <h2 className="text-sm font-semibold">GitHub OAuth 2.0</h2>
            </div>
            {user?.github_username ? (
              <Badge tone="success">Connected as @{user.github_username}</Badge>
            ) : (
              <Badge tone="neutral">Not linked</Badge>
            )}
          </div>
          <p className="text-xs text-zinc-400">
            Authorize DiffSentry via GitHub OAuth to import private/public repositories, inspect diffs, and publish review comments.
          </p>
          <div className="flex flex-wrap gap-2">
            <Button
              onClick={() => {
                if (oauthInfo?.configured && oauthInfo?.url) {
                  window.location.href = oauthInfo.url;
                } else {
                  addToast(oauthInfo?.message || "Set GITHUB_CLIENT_ID & GITHUB_CLIENT_SECRET in backend environment.", "error");
                }
              }}
            >
              <ExternalLink className="h-4 w-4" />
              Authorize with GitHub
            </Button>
            <Button variant="secondary" onClick={() => fetchRemote()} disabled={fetchingRemote}>
              <RefreshCw className={`h-4 w-4 ${fetchingRemote ? "animate-spin" : ""}`} />
              Browse Authorized Repos
            </Button>
          </div>
        </Card>

        <Card className="space-y-4">
          <div className="flex items-center gap-2.5">
            <KeyRound className="h-5 w-5 text-emerald-400" />
            <h2 className="text-sm font-semibold">Scoped Token Connection (Encrypted at Rest)</h2>
          </div>
          <p className="text-xs text-zinc-400">
            Tokens are encrypted with Fernet symmetric encryption before database storage and never returned in API responses.
          </p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              connectMutation.mutate({ account_login: accountLogin, access_token: accessToken });
            }}
            className="space-y-3"
          >
            <Input
              placeholder="GitHub username or org (e.g. kancharla-ajay-kumar)"
              value={accountLogin}
              onChange={(e) => setAccountLogin(e.target.value)}
              required
            />
            <Input
              type="password"
              placeholder="Scoped GitHub Token (ghp_... / github_pat_...)"
              value={accessToken}
              onChange={(e) => setAccessToken(e.target.value)}
              required
            />
            <Button type="submit" disabled={connectMutation.isPending}>
              Save Encrypted Connection
            </Button>
          </form>
        </Card>
      </div>

      <Card className="space-y-4">
        <h3 className="text-sm font-semibold">Active Organization Connections</h3>
        {isLoading ? (
          <LoadingSpinner />
        ) : connections.length === 0 ? (
          <p className="text-xs text-zinc-400">No scoped token connections stored yet. Public repositories can also be imported directly by owner/name.</p>
        ) : (
          <div className="divide-y divide-border">
            {connections.map((c) => (
              <div key={c.id} className="py-3 flex items-center justify-between">
                <div>
                  <p className="text-sm font-medium">{c.account_login}</p>
                  <p className="text-xs text-zinc-500">Scopes: {c.scopes}</p>
                </div>
                <Badge tone="success">
                  <CheckCircle2 className="h-3 w-3" /> Active
                </Badge>
              </div>
            ))}
          </div>
        )}
      </Card>

      {remoteRepos?.repositories?.length > 0 && (
        <Card className="space-y-4">
          <h3 className="text-sm font-semibold">Authorized GitHub Repositories</h3>
          <div className="grid md:grid-cols-2 gap-3">
            {remoteRepos.repositories.map((repo) => (
              <div key={repo.id} className="flex items-center justify-between p-3 rounded-lg border border-border bg-background">
                <div className="min-w-0 pr-3">
                  <p className="text-sm font-medium truncate">{repo.full_name}</p>
                  <p className="text-xs text-zinc-500">{repo.language || "Unknown"} · {repo.private ? "Private" : "Public"}</p>
                </div>
                <Button size="sm" onClick={() => importMutation.mutate(repo.full_name)} disabled={importMutation.isPending}>
                  Import
                </Button>
              </div>
            ))}
          </div>
        </Card>
      )}
    </AppShell>
  );
}
