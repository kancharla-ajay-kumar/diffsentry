"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { Github, Loader2 } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { apiRequest } from "@/lib/apiClient";
import { Button, Card, Input } from "@/components/ui/Primitives";
import MarketingNav from "@/components/layout/MarketingNav";

export default function LoginPage() {
  const router = useRouter();
  const { login, addToast } = useAuth();
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm();
  const [serverError, setServerError] = useState("");

  const onSubmit = async (values) => {
    setServerError("");
    try {
      await login(values.email, values.password);
      router.push("/dashboard");
    } catch (err) {
      setServerError(err.message || "Sign in failed");
    }
  };

  const handleGithubLogin = async () => {
    try {
      const res = await apiRequest("/auth/github/url?redirect_to=/dashboard");
      if (res.configured && res.url) {
        window.location.href = res.url;
      } else {
        addToast(res.message || "GitHub OAuth is not configured on backend yet.", "error");
      }
    } catch (err) {
      addToast(err.message, "error");
    }
  };

  return (
    <div className="min-h-screen bg-background text-foreground">
      <MarketingNav />
      <div className="flex items-center justify-center px-4 py-16">
        <Card className="w-full max-w-md space-y-5">
          <div>
            <h1 className="text-xl font-bold">Sign in to DiffSentry</h1>
            <p className="text-xs text-zinc-400 mt-1">
              Access your organization repositories, PR reviews, and security telemetry.
            </p>
          </div>

          {serverError && (
            <div className="rounded-lg border border-red-700 bg-red-950/50 px-3 py-2 text-xs text-red-200">
              {serverError}
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div>
              <label className="block text-xs font-medium mb-1">Work Email</label>
              <Input
                type="email"
                placeholder="engineer@company.com"
                {...register("email", { required: "Email is required" })}
              />
              {errors.email && <p className="text-xs text-red-400 mt-1">{errors.email.message}</p>}
            </div>

            <div>
              <label className="block text-xs font-medium mb-1">Password</label>
              <Input
                type="password"
                placeholder="••••••••"
                {...register("password", { required: "Password is required" })}
              />
              {errors.password && <p className="text-xs text-red-400 mt-1">{errors.password.message}</p>}
            </div>

            <Button type="submit" className="w-full" disabled={isSubmitting}>
              {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
              Sign In
            </Button>
          </form>

          <div className="relative">
            <div className="absolute inset-0 flex items-center">
              <span className="w-full border-t border-border" />
            </div>
            <div className="relative flex justify-center text-xs uppercase">
              <span className="bg-surface px-2 text-zinc-500">Or continue with</span>
            </div>
          </div>

          <Button variant="secondary" className="w-full" type="button" onClick={handleGithubLogin}>
            <Github className="h-4 w-4" />
            Continue with GitHub
          </Button>

          <p className="text-center text-xs text-zinc-400">
            New to DiffSentry?{" "}
            <Link href="/register" className="text-indigo-400 hover:underline">
              Create an account
            </Link>
          </p>
        </Card>
      </div>
    </div>
  );
}
