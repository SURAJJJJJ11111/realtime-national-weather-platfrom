"use client";
import { useCallback, useEffect, useState } from "react";
import BulletinShell from "@/components/bulletin/BulletinShell";
import { formatTimeIST } from "@/lib/bulletin";
import { extractErrorMessage, getCookie } from "@/lib/apiError";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function apiFetch<T>(
  path: string,
  opts: RequestInit = {},
  onError?: (msg: string) => void
): Promise<T | null> {
  try {
    const method = (opts.method ?? "GET").toUpperCase();
    const csrf = ["POST", "PUT", "PATCH", "DELETE"].includes(method) ? getCookie("nwip_csrf") : null;
    const headers: Record<string, string> = {
      ...(csrf ? { "X-CSRF-Token": csrf } : {}),
      ...((opts.headers as Record<string, string>) ?? {}),
    };
    const r = await fetch(`${API_BASE}/api/v1${path}`, { ...opts, credentials: "include", headers });
    if (r.status === 401) {
      window.location.href = "/auth/login";
      return null;
    }
    if (!r.ok) {
      const err: { detail?: unknown } = await r.json().catch(() => ({}));
      onError?.(extractErrorMessage(err.detail, `Request failed (${r.status})`));
      return null;
    }
    return (await r.json()) as T;
  } catch {
    onError?.("Network error contacting backend.");
    return null;
  }
}

interface PendingReport {
  id: string;
  title: string;
  description: string;
  state: string;
  category?: string;
  credibility_score?: number;
  created_at: string;
}

interface AuditEntry {
  id: string;
  actor_role: string;
  action: string;
  target_id: string;
  created_at: string;
}

export default function AdminPage() {
  const [pending, setPending] = useState<PendingReport[]>([]);
  const [audit, setAudit] = useState<AuditEntry[]>([]);
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    const [p, a] = await Promise.all([
      apiFetch<{ items?: PendingReport[] }>("/admin/reports/pending?page_size=50", {}, setError),
      apiFetch<{ items?: AuditEntry[] }>("/admin/audit-logs?page_size=25", {}, setError),
    ]);
    if (p?.items) setPending(p.items);
    if (a?.items) setAudit(a.items);
    setLoading(false);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const reviewReport = useCallback(
    async (id: string, action: "accept" | "reject" | "flag") => {
      const res = await apiFetch<Record<string, unknown>>(`/admin/reports/${id}/review?action=${action}`, {
        method: "PATCH",
      });
      if (res) {
        setNotice(`Logged to audit trail at ${formatTimeIST()} IST`);
        setPending((prev) => prev.filter((r) => r.id !== id));
        setSelectedIdx((idx) => Math.max(0, idx - 1));
        load();
      }
    },
    [load]
  );

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (pending.length === 0) return;
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      const k = e.key.toLowerCase();
      if (k === "j") setSelectedIdx((i) => Math.min(pending.length - 1, i + 1));
      else if (k === "k") setSelectedIdx((i) => Math.max(0, i - 1));
      else if (k === "a") reviewReport(pending[selectedIdx].id, "accept");
      else if (k === "f") reviewReport(pending[selectedIdx].id, "flag");
      else if (k === "r") reviewReport(pending[selectedIdx].id, "reject");
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [pending, selectedIdx, reviewReport]);

  async function logout() {
    await apiFetch("/auth/logout", { method: "POST" });
    window.location.href = "/auth/login";
  }

  return (
    <BulletinShell>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-semibold text-slate-900 dark:text-white">Moderation &amp; Audit Queue</h1>
            <p className="text-xs font-mono text-slate-500 dark:text-slate-400">
              [A] Accept · [F] Flag · [R] Reject · [J/K] Next/Prev
            </p>
          </div>
          <button type="button" onClick={logout} className="px-3 py-1.5 text-xs font-medium rounded-md border border-slate-300 dark:border-slate-700 text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800">
            Sign Out
          </button>
        </div>

        {error && (
          <p role="alert" className="px-3 py-2 text-xs font-mono rounded-md bg-red-50 text-red-700 border border-red-200 dark:bg-red-950/50 dark:text-red-300 dark:border-red-800">
            {error}
          </p>
        )}

        {notice && (
          <p role="status" className="px-3 py-2 text-xs font-mono rounded-md bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800">
            {notice}
          </p>
        )}

        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md overflow-hidden">
          {loading ? (
            <div className="p-6 space-y-3 animate-pulse">
              {[0, 1, 2].map((i) => (
                <div key={i} className="h-10 bg-slate-100 dark:bg-slate-800 rounded" />
              ))}
            </div>
          ) : pending.length === 0 ? (
            <p className="p-6 text-sm text-slate-500 dark:text-slate-400">
              No pending reports awaiting moderation.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-slate-800 text-xs font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    <th scope="col" className="py-3 px-4">#</th>
                    <th scope="col" className="py-3 px-4">Report</th>
                    <th scope="col" className="py-3 px-4">State</th>
                    <th scope="col" className="py-3 px-4">Category</th>
                    <th scope="col" className="py-3 px-4">Score</th>
                    <th scope="col" className="py-3 px-4">Time</th>
                    <th scope="col" className="py-3 px-4">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {pending.map((r, idx) => (
                    <tr key={r.id} className={idx === selectedIdx ? "bg-blue-50/60 dark:bg-blue-950/30" : "hover:bg-slate-50 dark:hover:bg-slate-800/50"}>
                      <td className="py-3 px-4 font-mono text-xs text-slate-500">{String(idx + 1).padStart(2, "0")}</td>
                      <td className="py-3 px-4">
                        <div className="text-sm font-medium text-slate-900 dark:text-slate-100">{r.title}</div>
                        <div className="text-xs text-slate-500 dark:text-slate-400">{r.description}</div>
                      </td>
                      <td className="py-3 px-4 text-sm text-slate-700 dark:text-slate-300">{r.state}</td>
                      <td className="py-3 px-4 text-xs text-slate-600 dark:text-slate-400">{r.category ?? "—"}</td>
                      <td className="py-3 px-4 font-mono text-sm">
                        {r.credibility_score != null ? `${Math.round(r.credibility_score * 100)}%` : "—"}
                      </td>
                      <td className="py-3 px-4 font-mono text-xs text-slate-500">{formatTimeIST(r.created_at)} IST</td>
                      <td className="py-3 px-4 whitespace-nowrap text-xs font-medium space-x-2">
                        <button type="button" onClick={() => reviewReport(r.id, "accept")} className="text-[#1d4ed8] dark:text-blue-400 hover:underline">Accept</button>
                        <button type="button" onClick={() => reviewReport(r.id, "flag")} className="text-amber-600 dark:text-amber-400 hover:underline">Flag</button>
                        <button type="button" onClick={() => reviewReport(r.id, "reject")} className="text-red-600 dark:text-red-400 hover:underline">Reject</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <section aria-label="Audit log" className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md overflow-hidden">
          <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">Recent Audit Trail</h2>
          </div>
          {audit.length === 0 ? (
            <p className="p-4 text-sm text-slate-500 dark:text-slate-400">No audit entries recorded.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-slate-800 text-xs font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    <th scope="col" className="py-2.5 px-4">Time</th>
                    <th scope="col" className="py-2.5 px-4">Role</th>
                    <th scope="col" className="py-2.5 px-4">Action</th>
                    <th scope="col" className="py-2.5 px-4">Target ID</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {audit.map((a) => (
                    <tr key={a.id}>
                      <td className="py-2.5 px-4 font-mono text-xs text-slate-500">{formatTimeIST(a.created_at)} IST</td>
                      <td className="py-2.5 px-4 text-xs uppercase text-slate-600 dark:text-slate-400">{a.actor_role}</td>
                      <td className="py-2.5 px-4 font-mono text-xs text-slate-900 dark:text-slate-100">{a.action}</td>
                      <td className="py-2.5 px-4 font-mono text-xs text-slate-500">{a.target_id}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>
    </BulletinShell>
  );
}
