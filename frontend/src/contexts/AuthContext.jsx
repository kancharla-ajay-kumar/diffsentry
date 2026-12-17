"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiRequest, getStoredOrgId, getStoredToken, setStoredOrgId, setStoredToken } from "@/lib/apiClient";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [organizations, setOrganizations] = useState([]);
  const [activeOrgId, setActiveOrgId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [theme, setTheme] = useState(() => {
    if (typeof window !== "undefined") {
      return localStorage.getItem("diffsentry_theme") || "dark";
    }
    return "dark";
  });
  const [toasts, setToasts] = useState([]);

  const addToast = useCallback((message, type = "info") => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setToasts((prev) => [...prev, { id, message, type }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4500);
  }, []);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => {
      const next = prev === "dark" ? "light" : "dark";
      if (typeof document !== "undefined") {
        document.documentElement.classList.remove("dark", "light");
        document.documentElement.classList.add(next);
        localStorage.setItem("diffsentry_theme", next);
      }
      return next;
    });
  }, []);

  const refreshSession = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setOrganizations([]);
      setLoading(false);
      return;
    }
    try {
      const data = await apiRequest("/auth/me");
      setUser(data.user);
      const orgs = data.organizations || [];
      setOrganizations(orgs);
      const savedOrg = getStoredOrgId();
      const validOrg = orgs.find((o) => o.id === savedOrg)?.id || orgs[0]?.id || null;
      setActiveOrgId(validOrg);
      setStoredOrgId(validOrg);
    } catch {
      setUser(null);
      setOrganizations([]);
      setStoredToken(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (typeof document !== "undefined") {
      document.documentElement.classList.remove("dark", "light");
      document.documentElement.classList.add(theme);
    }
  }, [theme]);

  useEffect(() => {
    const timer = setTimeout(() => {
      refreshSession();
    }, 0);
    return () => clearTimeout(timer);
  }, [refreshSession]);

  const applyAuthData = useCallback((data) => {
    setStoredToken(data.access_token);
    setUser(data.user);
    const orgs = data.organizations || [];
    setOrganizations(orgs);
    const firstOrg = orgs[0]?.id || null;
    setActiveOrgId(firstOrg);
    setStoredOrgId(firstOrg);
  }, []);

  const login = async (email, password) => {
    const data = await apiRequest("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    applyAuthData(data);
    addToast("Signed in to DiffSentry", "success");
    return data;
  };

  const register = async (payload) => {
    const data = await apiRequest("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    applyAuthData(data);
    addToast("Workspace created successfully", "success");
    return data;
  };

  const logout = async () => {
    try {
      await apiRequest("/auth/logout", { method: "POST" });
    } catch {
      // ignore
    }
    setStoredToken(null);
    setStoredOrgId(null);
    setUser(null);
    setOrganizations([]);
    setActiveOrgId(null);
    addToast("Signed out", "info");
  };

  const switchOrganization = (orgId) => {
    setActiveOrgId(orgId);
    setStoredOrgId(orgId);
    addToast("Switched active organization", "info");
  };

  const activeOrg = organizations.find((o) => o.id === activeOrgId) || organizations[0] || null;

  return (
    <AuthContext.Provider
      value={{
        user,
        organizations,
        activeOrg,
        activeOrgId,
        loading,
        theme,
        toggleTheme,
        login,
        register,
        logout,
        refreshSession,
        switchOrganization,
        addToast,
      }}
    >
      {children}
      {/* Toast Notification Stack */}
      <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm">
        {toasts.map((t) => (
          <div
            key={t.id}
            role="status"
            className={`px-4 py-3 rounded-lg border text-sm shadow-lg backdrop-blur-md transition-all ${
              t.type === "error"
                ? "bg-red-950/90 border-red-700 text-red-100"
                : t.type === "success"
                ? "bg-emerald-950/90 border-emerald-700 text-emerald-100"
                : "bg-elevated/95 border-border text-foreground"
            }`}
          >
            {t.message}
          </div>
        ))}
      </div>
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
