"use client";
import { FormEvent, useState } from "react";
import Link from "next/link";
import BulletinShell from "@/components/bulletin/BulletinShell";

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
        body: JSON.stringify({
          full_name: fullName,
          username,
          email,
          password,
        }),
      });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.detail ?? "Registration failed");
      }
      setDone(true);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Registration failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <BulletinShell>
      <div className="max-w-md">
        <div className="section-rule mb-6">
          <span className="font-label text-[var(--ink-2)] block">Observer Registration</span>
          <h1 className="text-2xl font-semibold">Create Account</h1>
        </div>

        {done ? (
          <div className="border-t border-b border-[var(--rule)] py-5 space-y-3">
            <p className="font-label text-[var(--ok)]">Account Created</p>
            <p>You may now sign in with your registered credentials.</p>
            <Link href="/auth/login" className="btn-ink inline-block">
              Proceed to Sign In
            </Link>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-5">
            <div>
              <label htmlFor="reg-name" className="font-label block mb-1">01. Full Name</label>
              <input id="reg-name" type="text" required value={fullName} onChange={(e) => setFullName(e.target.value)} className="paper-input" />
            </div>
            <div>
              <label htmlFor="reg-user" className="font-label block mb-1">02. Username</label>
              <input id="reg-user" type="text" required value={username} onChange={(e) => setUsername(e.target.value)} className="paper-input" />
            </div>
            <div>
              <label htmlFor="reg-email" className="font-label block mb-1">03. Email Address</label>
              <input id="reg-email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className="paper-input" />
            </div>
            <div>
              <label htmlFor="reg-pass" className="font-label block mb-1">04. Password</label>
              <input id="reg-pass" type="password" required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} className="paper-input" />
            </div>

            {error && (
              <p role="alert" className="text-sm text-[var(--alert)] border-l-2 border-[var(--alert)] pl-3">
                {error}
              </p>
            )}

            <div className="flex items-center justify-between pt-2">
              <button type="submit" disabled={loading} className="btn-ink">
                {loading ? "Updating..." : "Register"}
              </button>
              <Link href="/auth/login" className="font-label">
                Sign In
              </Link>
            </div>
          </form>
        )}
      </div>
    </BulletinShell>
  );
}
