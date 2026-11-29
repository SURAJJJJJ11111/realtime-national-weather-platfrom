"use client";
import { FormEvent, useState } from "react";
import Link from "next/link";
import BulletinShell from "@/components/bulletin/BulletinShell";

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
        const data = await res.json().catch(() => ({}));
        throw new Error(data.detail ?? "Invalid email or password");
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
      <div className="max-w-md">
        <div className="section-rule mb-6">
          <span className="font-label text-[var(--ink-2)] block">Duty Officer Access</span>
          <h1 className="text-2xl font-semibold">Sign In</h1>
        </div>

        <form onSubmit={handleSubmit} className="space-y-5">
          <div>
            <label htmlFor="login-email" className="font-label block mb-1">
              01. Email Address
            </label>
            <input
              id="login-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="admin@nwip.dev"
              className="paper-input"
            />
          </div>

          <div>
            <label htmlFor="login-pass" className="font-label block mb-1">
              02. Password
            </label>
            <input
              id="login-pass"
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="paper-input"
            />
          </div>

          {error && (
            <p role="alert" className="text-sm text-[var(--alert)] border-l-2 border-[var(--alert)] pl-3">
              {error}
            </p>
          )}

          <div className="flex items-center justify-between pt-2">
            <button type="submit" disabled={loading} className="btn-ink">
              {loading ? "Updating..." : "Sign In"}
            </button>
            <Link href="/auth/register" className="font-label">
              Register Account
            </Link>
          </div>
        </form>
      </div>
    </BulletinShell>
  );
}
