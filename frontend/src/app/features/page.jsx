"use client";

import React from "react";
import Link from "next/link";
import { Cpu, Database, GitBranch, KeyRound, Layers, ShieldCheck, Wrench } from "lucide-react";
import MarketingNav from "@/components/layout/MarketingNav";
import { Button, Card } from "@/components/ui/Primitives";

const MODULES = [
  {
    icon: GitBranch,
    title: "GitHub OAuth & Signed Webhooks",
    points: [
      "HMAC-SHA256 webhook verification with X-GitHub-Delivery deduplication",
      "Automatic sync for branches, commits, PR diffs, and file trees",
      "Inline review comments and GitHub Check Run status publishing",
    ],
  },
  {
    icon: Cpu,
    title: "Context-Aware AI Review Engine",
    points: [
      "Groq & OpenAI-compatible provider with automatic fallback & cost tracking",
      "Prompt-injection isolation wrapping untrusted source code & PR text",
      "Line-number & code-evidence verification against unified diff hunks",
    ],
  },
  {
    icon: ShieldCheck,
    title: "Multi-Scanner Security Intelligence",
    points: [
      "Bandit + Semgrep + OWASP Top 10 pattern checks",
      "High-entropy & regex secret detection with automatic redaction",
      "OSV.dev CVE matching & CycloneDX 1.5 SBOM export",
    ],
  },
  {
    icon: Database,
    title: "pgvector Repository Intelligence",
    points: [
      "Incremental SHA-256 indexing skips unchanged files",
      "Tree-sitter AST symbol & import graph extraction",
      "Cosine similarity retrieval for cross-file context",
    ],
  },
  {
    icon: Layers,
    title: "Explainable Bug & Impact Analysis",
    points: [
      "Churn, complexity, defect history, and fan-out weighted risk scoring",
      "Interactive dependency graph highlighting affected modules & tests",
      "Per-factor contribution breakdown on every pull request",
    ],
  },
  {
    icon: Wrench,
    title: "AI Fix Assistant & Test Synthesizer",
    points: [
      "Side-by-side patch preview & alternative fix generation (never auto-merged)",
      "Unit, integration, negative, and regression test generation",
      "Coverage gap detector & isolated container execution support",
    ],
  },
];

export default function FeaturesPage() {
  return (
    <div className="min-h-screen bg-background text-foreground">
      <MarketingNav />
      <main className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-16 space-y-12">
        <div className="max-w-3xl">
          <h1 className="text-3xl sm:text-4xl font-bold tracking-tight">Platform Capabilities</h1>
          <p className="mt-3 text-zinc-400">
            Every DiffSentry module is backed by deterministic parsers, verifiable evidence rules, and multi-tenant PostgreSQL persistence.
          </p>
        </div>

        <div className="grid md:grid-cols-2 gap-6">
          {MODULES.map((m) => {
            const Icon = m.icon;
            return (
              <Card key={m.title}>
                <div className="flex items-center gap-3 mb-4">
                  <div className="p-2 rounded-lg bg-accent/15 text-indigo-400">
                    <Icon className="h-5 w-5" />
                  </div>
                  <h2 className="text-base font-semibold">{m.title}</h2>
                </div>
                <ul className="space-y-2 text-xs text-zinc-300">
                  {m.points.map((p) => (
                    <li key={p} className="flex items-start gap-2">
                      <KeyRound className="h-3.5 w-3.5 text-emerald-400 shrink-0 mt-0.5" />
                      <span>{p}</span>
                    </li>
                  ))}
                </ul>
              </Card>
            );
          })}
        </div>

        <div className="flex gap-3">
          <Link href="/register">
            <Button size="lg">Deploy Your Workspace</Button>
          </Link>
          <Link href="/pricing">
            <Button variant="secondary" size="lg">
              Compare Plans
            </Button>
          </Link>
        </div>
      </main>
    </div>
  );
}
