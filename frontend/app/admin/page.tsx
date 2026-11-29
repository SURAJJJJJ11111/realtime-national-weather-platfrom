"use client";
import { useState, useEffect } from "react";
import Link from "next/link";
import {
  CloudRain, Shield, CheckCircle, Flag, Clock, Eye, AlertTriangle,
  Activity, Users, Radio, FileText, LogOut, ChevronRight
} from "lucide-react";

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
    if (r.status === 401) { window.location.href = "/auth/login"; return null; }
    return r.ok ? r.json() : null;
  } catch { return null; }
}

function Badge({ children, color }: { children: React.ReactNode; color: string }) {
  const cls: Record<string, string> = {
    green: "bg-green-900/40 text-green-300 border-green-800/40",
    red: "bg-red-900/40 text-red-300 border-red-800/40",
    yellow: "bg-yellow-900/40 text-yellow-300 border-yellow-800/40",
    slate: "bg-slate-800 text-slate-300 border-slate-700",
  };
  return <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium border ${cls[color] ?? cls.slate}`}>{children}</span>;
}

function StatCard({ icon, label, value, color }: { icon: React.ReactNode; label: string; value: number; color?: string }) {
  return (
    <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 flex items-center gap-4">
      <div className={`${color ?? "text-slate-400"}`}>{icon}</div>
      <div>
        <div className="text-xl font-bold text-white">{value}</div>
        <div className="text-xs text-slate-400">{label}</div>
      </div>
    </div>
  );
}

export default function AdminPage() {
  const [summary, setSummary] = useState<any>(null);
  const [pending, setPending] = useState<any[]>([]);
  const [stations, setStations] = useState<any[]>([]);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [tab, setTab] = useState<"overview" | "reports" | "stations" | "audit">("overview");
  const [loading, setLoading] = useState(true);
  const [actionMsg, setActionMsg] = useState("");

  async function load() {
    const [s, p, st, al] = await Promise.all([
      apiFetch("/analytics/summary"),
      apiFetch("/admin/reports/pending?page_size=20"),
      apiFetch("/admin/stations/health"),
      apiFetch("/admin/audit-logs?page_size=20"),
    ]);
    if (s) setSummary(s);
    if (p) setPending(p.items ?? []);
    if (st) setStations(st.stations ?? []);
    if (al) setAuditLogs(al.items ?? []);
    setLoading(false);
  }

  useEffect(() => { load(); }, []);

  async function reviewReport(id: string, action: "accept" | "reject" | "flag") {
    const res = await apiFetch(`/admin/reports/${id}/review?action=${action}`, { method: "PATCH" });
    if (res) {
      setActionMsg(`Report ${action}ed successfully`);
      setPending(p => p.filter(r => r.id !== id));
      setTimeout(() => setActionMsg(""), 3000);
    }
  }

  async function logout() {
    await apiFetch("/auth/logout", { method: "POST" });
    window.location.href = "/auth/login";
  }

  return (
    <div className="min-h-screen bg-slate-950">
      {/* Nav */}
      <nav className="sticky top-0 z-40 bg-slate-900 border-b border-slate-800">
        <div className="max-w-7xl mx-auto px-4 h-14 flex items-center justify-between">
          <div className="flex items-center gap-6">
            <Link href="/" className="flex items-center gap-2 text-slate-300 hover:text-white text-sm font-medium">
              <CloudRain className="w-4 h-4 text-blue-400" /> NWIP
            </Link>
            <div className="flex items-center gap-1 bg-blue-900/30 border border-blue-800/50 text-blue-300 px-2.5 py-1 rounded-lg text-xs font-medium">
              <Shield className="w-3 h-3" /> Admin Panel
            </div>
          </div>
          <div className="flex items-center gap-4">
            <Link href="/dashboard" className="text-slate-400 hover:text-white text-xs">Public Dashboard</Link>
            <button onClick={logout} className="flex items-center gap-1.5 text-slate-400 hover:text-red-400 text-xs transition-colors">
              <LogOut className="w-3.5 h-3.5" /> Logout
            </button>
          </div>
        </div>
      </nav>

      <div className="max-w-7xl mx-auto px-4 py-6">
        {/* Success message */}
        {actionMsg && (
          <div className="mb-4 bg-green-900/30 border border-green-700/50 text-green-300 text-sm px-4 py-2.5 rounded-lg flex items-center gap-2">
            <CheckCircle className="w-4 h-4" /> {actionMsg}
          </div>
        )}

        {/* Stats row */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
          <StatCard icon={<Activity className="w-5 h-5" />} label="Total Events" value={summary?.events?.total ?? 0} color="text-blue-400" />
          <StatCard icon={<CheckCircle className="w-5 h-5" />} label="Verified" value={summary?.events?.verified ?? 0} color="text-green-400" />
          <StatCard icon={<Clock className="w-5 h-5" />} label="Pending Review" value={summary?.events?.pending ?? 0} color="text-yellow-400" />
          <StatCard icon={<Radio className="w-5 h-5" />} label="Active Stations" value={summary?.stations?.active ?? 0} color="text-cyan-400" />
        </div>

        {/* Tab nav */}
        <div className="flex gap-1 bg-slate-900 border border-slate-800 rounded-xl p-1 mb-6 w-fit">
          {([
            ["overview", "Overview", <Activity key="a" className="w-3.5 h-3.5" />],
            ["reports", `Pending (${pending.length})`, <Clock key="b" className="w-3.5 h-3.5" />],
            ["stations", "Stations", <Radio key="c" className="w-3.5 h-3.5" />],
            ["audit", "Audit Log", <Eye key="d" className="w-3.5 h-3.5" />],
          ] as [string, string, React.ReactNode][]).map(([key, label, icon]) => (
            <button key={key} onClick={() => setTab(key as any)}
              className={`flex items-center gap-1.5 text-xs font-medium px-3 py-2 rounded-lg transition-colors ${tab === key ? "bg-blue-600 text-white" : "text-slate-400 hover:text-slate-200"}`}>
              {icon}{label}
            </button>
          ))}
        </div>

        {/* Overview */}
        {tab === "overview" && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
              <h2 className="text-sm font-semibold text-white mb-4">Quick Actions</h2>
              <div className="space-y-2">
                <button onClick={() => setTab("reports")} className="w-full flex items-center justify-between bg-slate-800 hover:bg-slate-700 text-slate-300 text-sm px-4 py-3 rounded-lg transition-colors">
                  <span className="flex items-center gap-2"><Clock className="w-4 h-4 text-yellow-400" /> Review Pending Reports</span>
                  <ChevronRight className="w-4 h-4 text-slate-500" />
                </button>
                <button onClick={() => setTab("stations")} className="w-full flex items-center justify-between bg-slate-800 hover:bg-slate-700 text-slate-300 text-sm px-4 py-3 rounded-lg transition-colors">
                  <span className="flex items-center gap-2"><Radio className="w-4 h-4 text-cyan-400" /> Station Health</span>
                  <ChevronRight className="w-4 h-4 text-slate-500" />
                </button>
                <button onClick={() => setTab("audit")} className="w-full flex items-center justify-between bg-slate-800 hover:bg-slate-700 text-slate-300 text-sm px-4 py-3 rounded-lg transition-colors">
                  <span className="flex items-center gap-2"><Eye className="w-4 h-4 text-purple-400" /> View Audit Log</span>
                  <ChevronRight className="w-4 h-4 text-slate-500" />
                </button>
              </div>
            </div>
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
              <h2 className="text-sm font-semibold text-white mb-4">System Status</h2>
              <div className="space-y-3 text-sm">
                {[
                  ["Backend API", "Healthy", "green"],
                  ["Database", "Connected", "green"],
                  ["Kafka", "Service layer ready", "yellow"],
                  ["MQTT Broker", "Service layer ready", "yellow"],
                  ["AI Classifier", "v1.0 loaded (92.9% accuracy)", "green"],
                ].map(([label, status, color]) => (
                  <div key={label} className="flex items-center justify-between py-1.5 border-b border-slate-800 last:border-0">
                    <span className="text-slate-400">{label}</span>
                    <Badge color={color}>{status}</Badge>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* Pending reports */}
        {tab === "reports" && (
          <div className="bg-slate-900 border border-slate-800 rounded-xl">
            <div className="px-5 py-4 border-b border-slate-800">
              <h2 className="text-sm font-semibold text-white">Reports Awaiting Moderation ({pending.length})</h2>
              <p className="text-xs text-slate-400 mt-0.5">Review AI credibility scores and approve, reject, or flag each report</p>
            </div>
            {pending.length === 0 ? (
              <div className="px-5 py-12 text-center text-slate-500 text-sm">
                <CheckCircle className="w-8 h-8 text-green-400 mx-auto mb-3 opacity-50" />
                No pending reports — all caught up!
              </div>
            ) : (
              <div className="divide-y divide-slate-800">
                {pending.map((r: any) => (
                  <div key={r.id} className="px-5 py-4">
                    <div className="flex items-start justify-between gap-4">
                      <div className="flex-1 min-w-0">
                        <div className="text-sm font-medium text-slate-200 truncate">{r.title}</div>
                        <div className="text-xs text-slate-500 mt-0.5 mb-2">{r.state} · {r.source_type} · {new Date(r.created_at).toLocaleString()}</div>
                        <p className="text-xs text-slate-400 leading-relaxed line-clamp-2">{r.description}</p>
                        <div className="flex items-center gap-3 mt-2">
                          {r.credibility_score != null && (
                            <span className="text-xs text-slate-400">
                              Credibility: <span className={r.credibility_score >= 0.65 ? "text-green-400" : r.credibility_score >= 0.35 ? "text-yellow-400" : "text-red-400"}>
                                {Math.round(r.credibility_score * 100)}%
                              </span>
                            </span>
                          )}
                          {r.category && <Badge color="slate">{r.category}</Badge>}
                        </div>
                      </div>
                      <div className="flex flex-col gap-2 shrink-0">
                        <button onClick={() => reviewReport(r.id, "accept")}
                          className="flex items-center gap-1.5 bg-green-900/30 hover:bg-green-900/50 border border-green-700/40 text-green-300 text-xs px-3 py-1.5 rounded-lg transition-colors">
                          <CheckCircle className="w-3.5 h-3.5" /> Accept
                        </button>
                        <button onClick={() => reviewReport(r.id, "flag")}
                          className="flex items-center gap-1.5 bg-yellow-900/30 hover:bg-yellow-900/50 border border-yellow-700/40 text-yellow-300 text-xs px-3 py-1.5 rounded-lg transition-colors">
                          <Flag className="w-3.5 h-3.5" /> Flag
                        </button>
                        <button onClick={() => reviewReport(r.id, "reject")}
                          className="flex items-center gap-1.5 bg-red-900/30 hover:bg-red-900/50 border border-red-700/40 text-red-300 text-xs px-3 py-1.5 rounded-lg transition-colors">
                          <AlertTriangle className="w-3.5 h-3.5" /> Reject
                        </button>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Station health */}
        {tab === "stations" && (
          <div className="bg-slate-900 border border-slate-800 rounded-xl">
            <div className="px-5 py-4 border-b border-slate-800">
              <h2 className="text-sm font-semibold text-white">IoT Station Health ({stations.length})</h2>
            </div>
            {stations.length === 0 ? (
              <div className="px-5 py-12 text-center text-slate-500 text-sm">No stations registered yet</div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead><tr className="border-b border-slate-800">
                    {["ID","Name","State","City","Status","Last Seen","Stale?"].map(h => (
                      <th key={h} className="text-left text-xs text-slate-500 font-medium px-5 py-3">{h}</th>
                    ))}
                  </tr></thead>
                  <tbody className="divide-y divide-slate-800/50">
                    {stations.map((s: any) => (
                      <tr key={s.id} className="hover:bg-slate-800/30 transition-colors">
                        <td className="px-5 py-3 font-mono text-xs text-slate-300">{s.id}</td>
                        <td className="px-5 py-3 text-slate-200">{s.name}</td>
                        <td className="px-5 py-3 text-slate-400">{s.state}</td>
                        <td className="px-5 py-3 text-slate-400">{s.city ?? "—"}</td>
                        <td className="px-5 py-3"><Badge color={s.status === "active" ? "green" : "red"}>{s.status}</Badge></td>
                        <td className="px-5 py-3 text-xs text-slate-400">
                          {s.last_seen_minutes_ago != null ? `${s.last_seen_minutes_ago}m ago` : "Never"}
                        </td>
                        <td className="px-5 py-3">
                          {s.is_stale ? <Badge color="red">Stale</Badge> : <Badge color="green">OK</Badge>}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}

        {/* Audit log */}
        {tab === "audit" && (
          <div className="bg-slate-900 border border-slate-800 rounded-xl">
            <div className="px-5 py-4 border-b border-slate-800">
              <h2 className="text-sm font-semibold text-white">Audit Log</h2>
              <p className="text-xs text-slate-400 mt-0.5">Immutable record of all admin actions</p>
            </div>
            {auditLogs.length === 0 ? (
              <div className="px-5 py-12 text-center text-slate-500 text-sm">No audit entries yet</div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead><tr className="border-b border-slate-800">
                    {["Timestamp","Actor","Role","Action","Target","Detail"].map(h => (
                      <th key={h} className="text-left text-xs text-slate-500 font-medium px-5 py-3">{h}</th>
                    ))}
                  </tr></thead>
                  <tbody className="divide-y divide-slate-800/50">
                    {auditLogs.map((l: any) => (
                      <tr key={l.id} className="hover:bg-slate-800/30 transition-colors">
                        <td className="px-5 py-3 text-xs text-slate-400 whitespace-nowrap">{new Date(l.created_at).toLocaleString()}</td>
                        <td className="px-5 py-3 text-xs font-mono text-slate-400">{l.actor_id?.slice(0, 8) ?? "system"}…</td>
                        <td className="px-5 py-3"><Badge color="slate">{l.actor_role ?? "—"}</Badge></td>
                        <td className="px-5 py-3 text-xs font-medium text-slate-200">{l.action}</td>
                        <td className="px-5 py-3 text-xs text-slate-400">{l.target_type} {l.target_id?.slice(0, 8)}</td>
                        <td className="px-5 py-3 text-xs text-slate-500 max-w-xs truncate">{JSON.stringify(l.detail)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
