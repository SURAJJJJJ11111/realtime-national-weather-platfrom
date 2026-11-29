"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import BulletinShell from "@/components/bulletin/BulletinShell";
import { useAlertStream } from "@/hooks/useWebSocket";
import { formatTimeIST, severityWord } from "@/lib/bulletin";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

interface AlertItem {
  id: string;
  event_id?: string | null;
  title: string;
  message?: string;
  severity: number | string;
  state?: string | null;
  created_at?: string;
}

interface ApiEventSummary {
  id: string;
  title: string;
  category: string;
  source_count: number;
  report_count: number;
  severity: number;
  state: string;
  updated_at: string;
}

const LEVELS = ["All", "Watch", "Warning", "Critical"] as const;

function normalizeLevel(sev: number | string): "Watch" | "Warning" | "Critical" {
  if (typeof sev === "number") return severityWord(sev);
  const s = sev.toLowerCase();
  if (s === "critical" || s === "high") return "Critical";
  if (s === "moderate" || s === "warning") return "Warning";
  return "Watch";
}

export default function AlertsPage() {
  const { items: wsAlerts } = useAlertStream();
  const [eventsAsAlerts, setEventsAsAlerts] = useState<AlertItem[]>([]);
  const [filter, setFilter] = useState<(typeof LEVELS)[number]>("All");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch(`${API_BASE}/api/v1/weather/events?page_size=100`)
      .then((r) => (r.ok ? r.json() : null))
      .then((data: { items?: ApiEventSummary[] } | null) => {
        if (data?.items) {
          setEventsAsAlerts(
            data.items.map((e) => ({
              id: e.id,
              event_id: e.id,
              title: e.title,
              message: `${e.category} · ${e.source_count} source(s), ${e.report_count} report(s)`,
              severity: e.severity,
              state: e.state,
              created_at: e.updated_at,
            }))
          );
        }
      })
      .finally(() => setLoading(false));
  }, []);

  const combined: AlertItem[] = [
    ...wsAlerts.map((a) => ({
      id: a.id,
      event_id: null,
      title: a.title,
      message: a.message,
      severity: a.severity,
      state: a.state,
      created_at: a.created_at,
    })),
    ...eventsAsAlerts,
  ];

  const filtered = combined.filter((a) => filter === "All" || normalizeLevel(a.severity) === filter);

  return (
    <BulletinShell issuedAt={combined[0]?.created_at}>
      <div className="space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-semibold text-slate-900 dark:text-white">Weather Alerts</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              Live WebSocket advisories and active multi-source alerts.
            </p>
          </div>
          <div className="inline-flex rounded-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 p-0.5" role="group" aria-label="Filter alerts">
            {LEVELS.map((lvl) => (
              <button
                key={lvl}
                type="button"
                onClick={() => setFilter(lvl)}
                className={`px-3 py-1 text-xs font-medium rounded-md transition-colors ${
                  filter === lvl ? "bg-[#1d4ed8] text-white" : "text-slate-600 dark:text-slate-300"
                }`}
              >
                {lvl}
              </button>
            ))}
          </div>
        </div>

        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md overflow-hidden">
          {loading ? (
            <div className="p-6 space-y-3 animate-pulse">
              {[0, 1, 2].map((i) => (
                <div key={i} className="h-10 bg-slate-100 dark:bg-slate-800 rounded" />
              ))}
            </div>
          ) : filtered.length === 0 ? (
            <p className="p-6 text-sm text-slate-500 dark:text-slate-400">
              No active alerts for this filter as of {formatTimeIST()} IST.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-slate-800 text-xs font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    <th scope="col" className="py-3 px-4">Level</th>
                    <th scope="col" className="py-3 px-4">Advisory</th>
                    <th scope="col" className="py-3 px-4">State</th>
                    <th scope="col" className="py-3 px-4">Detail</th>
                    <th scope="col" className="py-3 px-4">Issued</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {filtered.map((a) => {
                    const lvl = normalizeLevel(a.severity);
                    const chip =
                      lvl === "Critical"
                        ? "bg-red-50 text-red-700 border-red-200 dark:bg-red-950/50 dark:text-red-300 dark:border-red-800"
                        : lvl === "Warning"
                        ? "bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800"
                        : "bg-blue-50 text-[#1d4ed8] border-blue-200 dark:bg-blue-950/50 dark:text-blue-300 dark:border-blue-800";
                    return (
                      <tr key={a.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/50">
                        <td className="py-3 px-4">
                          <span className={`inline-flex px-2 py-0.5 text-xs font-medium rounded-md border ${chip}`}>{lvl}</span>
                        </td>
                        <td className="py-3 px-4 text-sm font-medium text-slate-900 dark:text-slate-100">
                          {a.event_id ? (
                            <Link href={`/events/${a.event_id}`} className="hover:text-[#1d4ed8] hover:underline">
                              {a.title}
                            </Link>
                          ) : (
                            a.title
                          )}
                        </td>
                        <td className="py-3 px-4 text-sm text-slate-600 dark:text-slate-400">{a.state ?? "—"}</td>
                        <td className="py-3 px-4 text-sm text-slate-500 dark:text-slate-400">{a.message ?? "—"}</td>
                        <td className="py-3 px-4 font-mono text-xs text-slate-500">{formatTimeIST(a.created_at)} IST</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </BulletinShell>
  );
}
