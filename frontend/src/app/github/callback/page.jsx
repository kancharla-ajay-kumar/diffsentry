"use client";

import React, { useEffect } from "react";
import { useRouter } from "next/navigation";
import { LoadingSpinner } from "@/components/ui/Primitives";
import { setStoredToken } from "@/lib/apiClient";
import { useAuth } from "@/contexts/AuthContext";

export default function GitHubCallbackPage() {
  const router = useRouter();
  const { refreshSession } = useAuth();

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const token = params.get("token");
    const nextPath = params.get("next") || "/dashboard";
    if (token) {
      setStoredToken(token);
      refreshSession().then(() => {
        router.replace(nextPath);
      });
    } else {
      router.replace("/login");
    }
  }, [router, refreshSession]);

  return (
    <div className="min-h-screen flex items-center justify-center bg-background">
      <LoadingSpinner label="Completing GitHub OAuth sign-in..." />
    </div>
  );
}
