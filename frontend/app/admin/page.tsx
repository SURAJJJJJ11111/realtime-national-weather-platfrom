"use client";
import { useCallback, useEffect, useState } from "react";
import BulletinShell from "@/components/bulletin/BulletinShell";
import { formatTimeIST } from "@/lib/bulletin";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

function getCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie.match(new RegExp(`(^| )${name}=([^;]+)`));
  return match ? decodeURIComponent(match[2]) : null;
}

async function apiFetch(path: string, opts: RequestInit = {}) {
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
    return r.ok ? r.json() : null;
  } catch {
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
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    const [p, a] = await Promise.all([
      apiFetch("/admin/reports/pending?page_size=50"),
      apiFetch("/admin/audit-logs?page_size=25"),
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
      const res = await apiFetch(`/admin/reports/${id}/review?action=${action}`, { method: "PATCH" });
      if (res) {
        const hhmm = formatTimeIST();
        setNotice(`Logged to audit trail at ${hhmm}`);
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
      <div className="section-rule mb-3 flex flex-col sm:flex-row sm:items-end justify-between gap-2">
        <div>
          <span className="font-label text-[var(--ink-2)] block">Duty Moderator Desk</span>
          <h1 className="text-2xl font-semibold">Verification &amp; Audit Queue</h1>
        </div>
        <div className="flex items-center gap-4">
          <span className="font-mono-tabular text-xs text-[var(--ink-2)]">
            [A] Accept  [F] Flag  [R] Reject  [J/K] Next/Prev
          </span>
          <button type="button" onClick={logout} className="btn-outline">
            Sign Out
          </button>
        </div>
      </div>

      {notice && (
        <p role="status" className="font-mono-tabular text-xs border-t border-b border-[var(--rule)] py-1.5 mb-3 text-[var(--ok)]">
          {notice}
        </p>
      )}

      {loading && <p className="font-label text-[var(--ink-2)] mb-2">Updating...</p>}

      {pending.length === 0 && !loading ? (
        <p className="text-sm text-[var(--ink-2)] py-6 border-t border-[var(--rule)]">
          No pending reports awaiting moderation as of {formatTimeIST()} IST.
        </p>
      ) : (
        <table className={`bulletin-table mb-10 ${loading ? "opacity-60" : ""}`}>
          <thead>
            <tr>
              <th>#</th>
              <th>Report</th>
              <th>State</th>
              <th>Category</th>
              <th>Score</th>
              <th>Time (IST)</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {pending.map((r, idx) => (
              <tr
                key={r.id}
                className={idx === selectedIdx ? "outline outline-1 outline-[var(--ink)]" : ""}
              >
                <td className="font-mono-tabular text-xs">{String(idx + 1).padStart(2, "0")}</td>
                <td>
                  <div className="font-semibold">{r.title}</div>
                  <div className="text-xs text-[var(--ink-2)]">{r.description}</div>
                </td>
                <td>{r.state}</td>
                <td className="font-label">{r.category ?? "—"}</td>
                <td className="font-mono-tabular text-sm">
                  {r.credibility_score != null ? `${Math.round(r.credibility_score * 100)}%` : "—"}
                </td>
                <td className="font-mono-tabular text-xs">{formatTimeIST(r.created_at)}</td>
                <td className="whitespace-nowrap font-label space-x-2">
                  <button type="button" onClick={() => reviewReport(r.id, "accept")} className="underline bg-transparent border-0 p-0 cursor-pointer font-label">
                    Accept
                  </button>
                  <button type="button" onClick={() => reviewReport(r.id, "flag")} className="underline bg-transparent border-0 p-0 cursor-pointer font-label text-[var(--warn)]">
                    Flag
                  </button>
                  <button type="button" onClick={() => reviewReport(r.id, "reject")} className="underline bg-transparent border-0 p-0 cursor-pointer font-label text-[var(--alert)]">
                    Reject
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <section aria-label="Audit trail">
        <div className="section-rule mb-2">
          <span className="font-label text-[var(--ink-2)] block">Immutable Record</span>
          <h2 className="text-xl font-semibold">Recent Audit Trail</h2>
        </div>
        {audit.length === 0 ? (
          <p className="text-sm text-[var(--ink-2)] py-4 border-t border-[var(--rule-muted)]">
            No audit entries recorded.
          </p>
        ) : (
          <table className="bulletin-table">
            <thead>
              <tr>
                <th>Time (IST)</th>
                <th>Role</th>
                <th>Action</th>
                <th>Target ID</th>
              </tr>
            </thead>
            <tbody>
              {audit.map((a) => (
                <tr key={a.id}>
                  <td className="font-mono-tabular text-xs">{formatTimeIST(a.created_at)}</td>
                  <td className="font-label">{a.actor_role}</td>
                  <td className="font-mono-tabular text-xs">{a.action}</td>
                  <td className="font-mono-tabular text-xs">{a.target_id}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </BulletinShell>
  );
}
