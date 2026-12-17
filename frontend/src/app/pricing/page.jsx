"use client";

import React from "react";
import Link from "next/link";
import { Check } from "lucide-react";
import MarketingNav from "@/components/layout/MarketingNav";
import { Badge, Button, Card } from "@/components/ui/Primitives";

const TIERS = [
  {
    name: "Developer Free",
    price: "$0",
    period: "forever",
    badge: "Active",
    features: [
      "Up to 5 connected GitHub repositories",
      "Deterministic SAST, Secret & OSV scanning",
      "Bring-your-own Groq / OpenAI-compatible key",
      "Explainable PR risk & impact graph",
      "Full CycloneDX SBOM export",
    ],
    cta: "Start Free",
    href: "/register",
  },
  {
    name: "Team Pro",
    price: "$29",
    period: "per seat / month",
    badge: "Recommended",
    features: [
      "Unlimited repositories & organizations",
      "Autonomous PR quality gates & GitHub check runs",
      "pgvector cross-repo semantic indexing",
      "Team precision, acceptance & LLM cost analytics",
      "Priority Celery worker concurrency",
    ],
    cta: "Create Team Workspace",
    href: "/register",
  },
  {
    name: "Enterprise Self-Hosted",
    price: "Custom",
    period: "annual license",
    badge: "VPC / Docker",
    features: [
      "Isolated container test execution cluster",
      "Private OpenAI-compatible / self-hosted LLM endpoints",
      "Immutable audit log SIEM export",
      "Custom Semgrep & OWASP policy packs",
      "Dedicated SLA & onboarding",
    ],
    cta: "Sign In to Configure",
    href: "/login",
  },
];

export default function PricingPage() {
  return (
    <div className="min-h-screen bg-background text-foreground">
      <MarketingNav />
      <main className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
        <div className="text-center max-w-2xl mx-auto mb-12">
          <h1 className="text-3xl sm:text-4xl font-bold tracking-tight">Simple, Transparent Pricing</h1>
          <p className="mt-3 text-sm text-zinc-400">
            Start on the free tier with full local or cloud deployment support. No hidden token markups.
          </p>
        </div>

        <div className="grid md:grid-cols-3 gap-6">
          {TIERS.map((tier) => (
            <Card key={tier.name} className="flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-3">
                  <h2 className="text-base font-semibold">{tier.name}</h2>
                  <Badge tone="accent">{tier.badge}</Badge>
                </div>
                <div className="flex items-baseline gap-1.5 my-4">
                  <span className="text-3xl font-bold">{tier.price}</span>
                  <span className="text-xs text-zinc-400">{tier.period}</span>
                </div>
                <ul className="space-y-2.5 text-xs text-zinc-300 mt-6">
                  {tier.features.map((f) => (
                    <li key={f} className="flex items-start gap-2">
                      <Check className="h-3.5 w-3.5 text-emerald-400 shrink-0 mt-0.5" />
                      <span>{f}</span>
                    </li>
                  ))}
                </ul>
              </div>
              <Link href={tier.href} className="mt-8 block">
                <Button className="w-full" variant={tier.badge === "Recommended" ? "primary" : "secondary"}>
                  {tier.cta}
                </Button>
              </Link>
            </Card>
          ))}
        </div>
      </main>
    </div>
  );
}
