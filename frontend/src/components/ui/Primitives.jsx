"use client";

import React from "react";
import { AlertTriangle, CheckCircle2, Info, Loader2, ShieldAlert } from "lucide-react";

export function Card({ children, className = "" }) {
  return (
    <div className={`rounded-xl border border-border bg-surface p-5 shadow-sm ${className}`}>
      {children}
    </div>
  );
}

export function Button({
  children,
  variant = "primary",
  size = "md",
  type = "button",
  className = "",
  disabled = false,
  ...props
}) {
  const variants = {
    primary: "bg-accent hover:bg-accent-hover text-white border border-transparent",
    secondary: "bg-elevated hover:bg-zinc-700/60 text-foreground border border-border",
    danger: "bg-red-600 hover:bg-red-700 text-white border border-transparent",
    ghost: "bg-transparent hover:bg-elevated text-zinc-400 hover:text-foreground border border-transparent",
  };
  const sizes = {
    sm: "px-3 py-1.5 text-xs",
    md: "px-4 py-2 text-sm",
    lg: "px-5 py-2.5 text-sm",
  };
  return (
    <button
      type={type}
      disabled={disabled}
      className={`inline-flex items-center justify-center gap-2 rounded-lg font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed ${variants[variant]} ${sizes[size]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}

export const Input = React.forwardRef(function Input({ className = "", ...props }, ref) {
  return (
    <input
      ref={ref}
      className={`w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground placeholder:text-zinc-500 focus:outline-none focus:ring-2 focus:ring-accent/60 ${className}`}
      {...props}
    />
  );
});

export const Select = React.forwardRef(function Select({ children, className = "", ...props }, ref) {
  return (
    <select
      ref={ref}
      className={`rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-accent/60 ${className}`}
      {...props}
    >
      {children}
    </select>
  );
});

export function Badge({ children, tone = "neutral", className = "" }) {
  const tones = {
    neutral: "bg-zinc-800/80 text-zinc-300 border-zinc-700",
    critical: "bg-red-500/15 text-red-400 border-red-500/30",
    high: "bg-orange-500/15 text-orange-400 border-orange-500/30",
    medium: "bg-amber-500/15 text-amber-400 border-amber-500/30",
    low: "bg-sky-500/15 text-sky-400 border-sky-500/30",
    success: "bg-emerald-500/15 text-emerald-400 border-emerald-500/30",
    accent: "bg-indigo-500/15 text-indigo-300 border-indigo-500/30",
  };
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium ${tones[tone] || tones.neutral} ${className}`}
    >
      {children}
    </span>
  );
}

export function SeverityBadge({ severity }) {
  const sev = (severity || "medium").toLowerCase();
  const icon =
    sev === "critical" ? (
      <ShieldAlert className="h-3 w-3" />
    ) : sev === "high" ? (
      <AlertTriangle className="h-3 w-3" />
    ) : (
      <Info className="h-3 w-3" />
    );
  return (
    <Badge tone={sev}>
      {icon}
      {sev.toUpperCase()}
    </Badge>
  );
}

export function LoadingSpinner({ label = "Loading..." }) {
  return (
    <div className="flex items-center justify-center py-12 text-zinc-400 gap-2 text-sm">
      <Loader2 className="h-4 w-4 animate-spin text-accent" />
      <span>{label}</span>
    </div>
  );
}

export function EmptyState({ icon: Icon = CheckCircle2, title, description, action }) {
  return (
    <div className="flex flex-col items-center justify-center text-center py-12 px-4 border border-dashed border-border rounded-xl bg-surface/40">
      <Icon className="h-8 w-8 text-zinc-500 mb-3" />
      <h3 className="text-sm font-semibold text-foreground">{title}</h3>
      <p className="text-xs text-zinc-400 mt-1 max-w-md">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ConfirmDialog({ open, title, description, confirmLabel = "Confirm", onConfirm, onCancel }) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
      <div className="w-full max-w-md rounded-xl border border-border bg-surface p-6 shadow-xl">
        <h3 className="text-base font-semibold text-foreground">{title}</h3>
        <p className="mt-2 text-sm text-zinc-400">{description}</p>
        <div className="mt-5 flex justify-end gap-2">
          <Button variant="secondary" onClick={onCancel}>
            Cancel
          </Button>
          <Button variant="danger" onClick={onConfirm}>
            {confirmLabel}
          </Button>
        </div>
      </div>
    </div>
  );
}
