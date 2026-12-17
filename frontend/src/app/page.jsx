"use client";

import React from "react";
import Link from "next/link";
import {
  Activity,
  ArrowRight,
  CheckCircle2,
  FlaskConical,
  GitPullRequest,
  Lock,
  Network,
  Shield,
  Sparkles,
} from "lucide-react";
import MarketingNav from "@/components/layout/MarketingNav";
import { Button, Card } from "@/components/ui/Primitives";

const PILLARS = [
  {
    icon: GitPullRequest,
    title: "Evidence-Verified PR Reviews",
    desc: "Combines Tree-sitter AST analysis, pgvector semantic context, and Groq LLMs with strict diff-line validation — zero fabricated lines.",
  },
  {
    icon: Shield,
    title: "Deterministic Security Engine",
    desc: "Bandit, Semgrep, OWASP rules, high-entropy secret detection, and real-time OSV.dev CVE scanning with CycloneDX SBOM export.",
  },
  {
    icon: Activity,
    title: "Explainable Bug Prediction",
    desc: "Quantifies regression probability from churn, cyclomatic complexity, historical defect density, and dependency coupling.",
  },
  {
    icon: Network,
    title: "Change Impact Graphs",
    desc: "Maps affected downstream modules, API endpoints, and related test suites before code merges into main.",
  },
  {
    icon: FlaskConical,
    title: "AI Test Synthesis",
    desc: "Generates unit, negative, and regression tests with an interactive editor and isolated container verification support.",
  },
  {
    icon: Lock,
    title: "Autonomous Quality Gates",
    desc: "Enforces configurable merge policies, GitHub check runs, RBAC permissions, and immutable organization audit logs.",
  },
];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-background text-foreground">
      <MarketingNav />

      <main>
        <section className="relative overflow-hidden border-b border-border py-20 lg:py-28">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 text-center">
            <div className="inline-flex items-center gap-2 rounded-full border border-accent/30 bg-accent/10 px-3.5 py-1 text-xs font-medium text-indigo-300 mb-6">
              <Sparkles className="h-3.5 w-3.5" />
              Pre-Production AI Code Intelligence & Security
            </div>
            <h1 className="text-4xl sm:text-6xl font-bold tracking-tight max-w-4xl mx-auto leading-tight">
              Catch Bugs, Vulnerabilities & Regressions Before Merge
            </h1>
            <p className="mt-6 text-base sm:text-lg text-zinc-400 max-w-2xl mx-auto">
              DiffSentry pairs deterministic static security scanners with repository-aware LLM reasoning,
              explainable risk scoring, and automated quality gates for modern engineering teams.
            </p>
            <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
              <Link href="/register">
                <Button size="lg">
                  Start Free Workspace
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
              <Link href="/features">
                <Button variant="secondary" size="lg">
                  Explore Architecture
                </Button>
              </Link>
            </div>

            <div className="mt-12 grid grid-cols-2 sm:grid-cols-4 gap-4 max-w-3xl mx-auto text-left">
              {[
                ["AST + pgvector", "Semantic cross-file retrieval"],
                ["SAST + OSV", "Bandit, Semgrep & CVE checks"],
                ["Explainable Risk", "Churn & complexity telemetry"],
                ["Zero Blind Trust", "Diff-line verified findings"],
              ].map(([k, v]) => (
                <div key={k} className="rounded-xl border border-border bg-surface/80 p-3.5">
                  <p className="text-xs font-semibold text-foreground">{k}</p>
                  <p className="text-[11px] text-zinc-400 mt-0.5">{v}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="py-20 max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between mb-10 gap-4">
            <div>
              <h2 className="text-2xl font-bold tracking-tight">Built for High-Reliability Engineering</h2>
              <p className="text-sm text-zinc-400 mt-1">
                Every finding distinguishes confirmed static analysis from AI hypotheses.
              </p>
            </div>
            <Link href="/pricing" className="text-sm text-indigo-400 hover:text-indigo-300 font-medium">
              View Plans & Deployment Tiers →
            </Link>
          </div>

          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-5">
            {PILLARS.map((item) => {
              const Icon = item.icon;
              return (
                <Card key={item.title} className="hover:border-zinc-700 transition-colors">
                  <div className="h-9 w-9 rounded-lg bg-accent/15 text-indigo-400 flex items-center justify-center mb-4">
                    <Icon className="h-4 w-4" />
                  </div>
                  <h3 className="text-sm font-semibold">{item.title}</h3>
                  <p className="text-xs text-zinc-400 mt-2 leading-relaxed">{item.desc}</p>
                </Card>
              );
            })}
          </div>
        </section>

        <section className="border-t border-border py-14 bg-surface/50">
          <div className="max-w-5xl mx-auto px-4 flex flex-col md:flex-row items-center justify-between gap-6">
            <div>
              <h3 className="text-xl font-semibold">Ready to secure your pull requests?</h3>
              <p className="text-sm text-zinc-400 mt-1 flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                Connect GitHub repositories in under 2 minutes with organization isolation.
              </p>
            </div>
            <Link href="/register">
              <Button size="lg">Create Organization</Button>
            </Link>
          </div>
        </section>
      </main>
    </div>
  );
}
