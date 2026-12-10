"use client";
import { FormEvent, useState } from "react";
import Link from "next/link";
import BulletinShell from "@/components/bulletin/BulletinShell";
import { extractErrorMessage } from "@/lib/apiError";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export default function RegisterPage() {
  const [fullName, setFullName] = useState("");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const res = await fetch(`${API_BASE}/api/v1/auth/register`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ full_name: fullName, username, email, password }),
      });
      if (!res.ok) {
        const data: { detail?: unknown } = await res.json().catch(() => ({}));
        throw new Error(extractErrorMessage(data.detail, "Registration failed"));
      }
      setDone(true);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Registration failed");
    } finally {
      setLoading(false);
    }
  }

  const inputCls =
    "w-full px-3 py-2 text-sm rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-900 dark:text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1d4ed8]";

  return (
    <BulletinShell>
      <div className="max-w-md mx-auto bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md p-6 space-y-5">
        <h1 className="text-xl font-semibold text-slate-900 dark:text-white">Create Account</h1>

        {done ? (
          <div className="space-y-3">
            <p className="text-sm text-emerald-700 dark:text-emerald-400">Account created successfully.</p>
            <Link href="/auth/login" className="inline-block px-4 py-2 text-sm font-medium rounded-md bg-[#1d4ed8] text-white">
              Sign In
            </Link>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="reg-name" className="block text-xs font-medium uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1">Full Name</label>
              <input id="reg-name" type="text" required value={fullName} onChange={(e) => setFullName(e.target.value)} className={inputCls} />
            </div>
            <div>
              <label htmlFor="reg-user" className="block text-xs font-medium uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1">Username</label>
              <input id="reg-user" type="text" required minLength={3} maxLength={50} pattern="[a-zA-Z0-9_-]+" title="3–50 characters: letters, digits, underscores, or hyphens (no spaces)" value={username} onChange={(e) => setUsername(e.target.value)} className={inputCls} />
            </div>
            <div>
              <label htmlFor="reg-email" className="block text-xs font-medium uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1">Email</label>
              <input id="reg-email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className={inputCls} />
            </div>
            <div>
              <label htmlFor="reg-pass" className="block text-xs font-medium uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1">Password</label>
              <input id="reg-pass" type="password" required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} className={inputCls} />
            </div>
            {error && <p role="alert" className="text-sm text-red-600 dark:text-red-400">{error}</p>}
            <div className="flex items-center justify-between pt-2">
              <button type="submit" disabled={loading} className="px-4 py-2 text-sm font-medium rounded-md bg-[#1d4ed8] text-white hover:bg-blue-800 disabled:opacity-50">
                {loading ? "Creating..." : "Register"}
              </button>
              <Link href="/auth/login" className="text-xs font-medium text-[#1d4ed8] dark:text-blue-400 hover:underline">
                Sign In
              </Link>
            </div>
          </form>
        )}
      </div>
    </BulletinShell>
  );
}
