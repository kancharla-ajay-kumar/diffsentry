"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  BarChart3,
  Bell,
  Boxes,
  Building2,
  Cpu,
  FileCode2,
  FlaskConical,
  GitBranch,
  GitPullRequest,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Network,
  PackageSearch,
  ScrollText,
  Settings,
  Shield,
  Sun,
  User,
  X,
} from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { LoadingSpinner, Select } from "@/components/ui/Primitives";

const NAV_GROUPS = [
  {
    label: "Workspace",
    items: [
      { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
      { href: "/repositories", label: "Repositories", icon: GitBranch },
      { href: "/pull-requests", label: "Pull Requests", icon: GitPullRequest },
      { href: "/github", label: "GitHub Auth", icon: FileCode2 },
    ],
  },
  {
    label: "Code Intelligence",
    items: [
      { href: "/security", label: "Security", icon: Shield },
      { href: "/predictions", label: "Bug Prediction", icon: Activity },
      { href: "/tests", label: "Test Generation", icon: FlaskConical },
      { href: "/impact", label: "Change Impact", icon: Network },
      { href: "/architecture", label: "Architecture", icon: Boxes },
      { href: "/dependencies", label: "Dependencies", icon: PackageSearch },
    ],
  },
  {
    label: "Governance & Telemetry",
    items: [
      { href: "/analytics", label: "Team Analytics", icon: BarChart3 },
      { href: "/ai-usage", label: "AI Observability", icon: Cpu },
      { href: "/notifications", label: "Notifications", icon: Bell },
      { href: "/organization", label: "Organization", icon: Building2 },
      { href: "/audit-logs", label: "Audit Logs", icon: ScrollText },
      { href: "/profile", label: "Profile", icon: User },
      { href: "/settings", label: "Settings", icon: Settings },
    ],
  },
];

export default function AppShell({ title, subtitle, actions, children }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, organizations, activeOrgId, switchOrganization, logout, loading, theme, toggleTheme } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [loading, user, router]);

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-background">
        <LoadingSpinner label="Loading DiffSentry workspace..." />
      </div>
    );
  }

  if (!user) return null;

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between p-3">
      <div className="space-y-5 overflow-y-auto code-scroll pr-1">
        <Link href="/dashboard" className="flex items-center gap-2.5 px-2 py-1.5">
          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-accent text-white font-bold text-xs">
            DS
          </div>
          <div>
            <span className="text-sm font-semibold tracking-tight text-foreground">DiffSentry</span>
            <span className="block text-[10px] text-zinc-500">Code Intelligence</span>
          </div>
        </Link>

        {organizations.length > 0 && (
          <div className="px-1">
            <label className="text-[10px] uppercase tracking-wider text-zinc-500 block mb-1">
              Organization
            </label>
            <Select
              aria-label="Active Organization"
              value={activeOrgId || ""}
              onChange={(e) => switchOrganization(e.target.value)}
              className="w-full text-xs py-1.5"
            >
              {organizations.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.name} ({o.role})
                </option>
              ))}
            </Select>
          </div>
        )}

        {NAV_GROUPS.map((group) => (
          <div key={group.label}>
            <p className="px-2 mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-zinc-500">
              {group.label}
            </p>
            <nav className="space-y-0.5">
              {group.items.map((item) => {
                const Icon = item.icon;
                const active = pathname === item.href || pathname?.startsWith(`${item.href}/`);
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={() => setMobileOpen(false)}
                    className={`flex items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-xs font-medium transition-colors ${
                      active
                        ? "bg-accent/15 text-indigo-300 border border-accent/30"
                        : "text-zinc-400 hover:bg-elevated hover:text-foreground border border-transparent"
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5 shrink-0" />
                    <span>{item.label}</span>
                  </Link>
                );
              })}
            </nav>
          </div>
        ))}
      </div>

      <div className="border-t border-border pt-3 mt-3 flex items-center justify-between px-2">
        <div className="min-w-0">
          <p className="text-xs font-medium text-foreground truncate">{user.full_name}</p>
          <p className="text-[11px] text-zinc-500 truncate">{user.email}</p>
        </div>
        <button
          onClick={logout}
          title="Sign out"
          aria-label="Sign out"
          className="p-1.5 rounded-lg text-zinc-400 hover:text-red-400 hover:bg-elevated"
        >
          <LogOut className="h-4 w-4" />
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-background text-foreground">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-60 shrink-0 border-r border-border bg-surface/70 sticky top-0 h-screen">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="w-64 bg-surface border-r border-border h-full">{sidebarContent}</div>
          <div className="flex-1 bg-black/60" onClick={() => setMobileOpen(false)} />
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 border-b border-border bg-background/85 backdrop-blur-md px-4 lg:px-8 py-3 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setMobileOpen(!mobileOpen)}
              className="lg:hidden p-1.5 rounded-lg border border-border text-zinc-400 hover:text-foreground"
              aria-label="Toggle navigation"
            >
              {mobileOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
            </button>
            <div className="min-w-0">
              <h1 className="text-base lg:text-lg font-semibold tracking-tight truncate">{title}</h1>
              {subtitle && <p className="text-xs text-zinc-400 truncate">{subtitle}</p>}
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            {actions}
            <button
              onClick={toggleTheme}
              aria-label="Toggle theme"
              title="Toggle theme"
              className="p-2 rounded-lg border border-border bg-surface hover:bg-elevated text-zinc-400 hover:text-foreground"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-8 max-w-7xl w-full mx-auto space-y-6">{children}</main>
      </div>
    </div>
  );
}
