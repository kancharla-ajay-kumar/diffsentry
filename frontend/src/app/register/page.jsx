"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { Loader2 } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { Button, Card, Input } from "@/components/ui/Primitives";
import MarketingNav from "@/components/layout/MarketingNav";

export default function RegisterPage() {
  const router = useRouter();
  const { register: registerAccount } = useAuth();
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm();
  const [serverError, setServerError] = useState("");

  const onSubmit = async (values) => {
    setServerError("");
    try {
      await registerAccount({
        full_name: values.full_name,
        email: values.email,
        password: values.password,
        organization_name: values.organization_name || undefined,
      });
      router.push("/dashboard");
    } catch (err) {
      setServerError(err.message || "Registration failed");
    }
  };

  return (
    <div className="min-h-screen bg-background text-foreground">
      <MarketingNav />
      <div className="flex items-center justify-center px-4 py-14">
        <Card className="w-full max-w-md space-y-5">
          <div>
            <h1 className="text-xl font-bold">Create your DiffSentry workspace</h1>
            <p className="text-xs text-zinc-400 mt-1">
              Includes organization isolation, RBAC, security scanning, and AI PR review policies.
            </p>
          </div>

          {serverError && (
            <div className="rounded-lg border border-red-700 bg-red-950/50 px-3 py-2 text-xs text-red-200">
              {serverError}
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div>
              <label className="block text-xs font-medium mb-1">Full Name</label>
              <Input
                placeholder="Ajay Kumar"
                {...register("full_name", { required: "Full name is required", minLength: { value: 2, message: "Min 2 chars" } })}
              />
              {errors.full_name && <p className="text-xs text-red-400 mt-1">{errors.full_name.message}</p>}
            </div>

            <div>
              <label className="block text-xs font-medium mb-1">Email</label>
              <Input
                type="email"
                placeholder="ajay@company.com"
                {...register("email", { required: "Email is required" })}
              />
              {errors.email && <p className="text-xs text-red-400 mt-1">{errors.email.message}</p>}
            </div>

            <div>
              <label className="block text-xs font-medium mb-1">Organization Name</label>
              <Input placeholder="Acme Engineering" {...register("organization_name")} />
            </div>

            <div>
              <label className="block text-xs font-medium mb-1">Password</label>
              <Input
                type="password"
                placeholder="At least 8 characters"
                {...register("password", {
                  required: "Password is required",
                  minLength: { value: 8, message: "Password must be at least 8 characters" },
                })}
              />
              {errors.password && <p className="text-xs text-red-400 mt-1">{errors.password.message}</p>}
            </div>

            <Button type="submit" className="w-full" disabled={isSubmitting}>
              {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
              Create Account
            </Button>
          </form>

          <p className="text-center text-xs text-zinc-400">
            Already registered?{" "}
            <Link href="/login" className="text-indigo-400 hover:underline">
              Sign in
            </Link>
          </p>
        </Card>
      </div>
    </div>
  );
}
