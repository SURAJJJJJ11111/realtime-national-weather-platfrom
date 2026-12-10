"use client";
import { FormEvent, useState } from "react";
import Link from "next/link";
import BulletinShell from "@/components/bulletin/BulletinShell";
import { extractErrorMessage } from "@/lib/apiError";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export default function LoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const res = await fetch(`${API_BASE}/api/v1/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ email, password }),
      });
      if (!res.ok) {
        const data: { detail?: unknown } = await res.json().catch(() => ({}));
        throw new Error(extractErrorMessage(data.detail, "Invalid email or password"));
      }
      await res.json();
      window.location.href = "/admin";
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <BulletinShell>
      <div className="max-w-md mx-auto bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md p-6 space-y-5">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 dark:text-white">Sign In</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">Moderator and administrator access</p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="login-email" className="block text-xs font-medium uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1">
              Email
            </label>
            <input
              id="login-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="admin@nwip.dev"
              className="w-full px-3 py-2 text-sm rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-900 dark:text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1d4ed8]"
            />
          </div>

          <div>
            <label htmlFor="login-pass" className="block text-xs font-medium uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1">
              Password
            </label>
            <input
              id="login-pass"
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full px-3 py-2 text-sm rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-900 dark:text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1d4ed8]"
            />
          </div>

          {error && (
            <p role="alert" className="text-sm text-red-600 dark:text-red-400">{error}</p>
          )}

          <div className="flex items-center justify-between pt-2">
            <button type="submit" disabled={loading} className="px-4 py-2 text-sm font-medium rounded-md bg-[#1d4ed8] text-white hover:bg-blue-800 disabled:opacity-50">
              {loading ? "Signing in..." : "Sign In"}
            </button>
            <Link href="/auth/register" className="text-xs font-medium text-[#1d4ed8] dark:text-blue-400 hover:underline">
              Register Account
            </Link>
          </div>
        </form>
      </div>
    </BulletinShell>
  );
}
