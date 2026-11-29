"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import BulletinShell from "@/components/bulletin/BulletinShell";
import { useAlertStream } from "@/hooks/useWebSocket";
import { formatTimeIST, severityClass, severityWord } from "@/lib/bulletin";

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
      .then((data) => {
        if (data?.items) {
          setEventsAsAlerts(
            data.items.map((e: any) => ({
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
      <div className="section-rule mb-4 flex flex-col sm:flex-row sm:items-end justify-between gap-3">
        <div>
          <span className="font-label text-[var(--ink-2)] block">Advisories &amp; Warnings</span>
          <h1 className="text-2xl font-semibold">Weather Alerts</h1>
        </div>

        <div className="flex flex-wrap items-center gap-x-3 font-label" role="group" aria-label="Filter alerts">
          {LEVELS.map((lvl, idx) => (
            <span key={lvl} className="inline-flex items-center">
              {idx > 0 && <span className="mr-3 text-[var(--rule-muted)]">/</span>}
              <button
                type="button"
                onClick={() => setFilter(lvl)}
                className={`bg-transparent border-0 p-0 cursor-pointer font-label ${
                  filter === lvl ? "underline decoration-2 font-bold text-[var(--ink)]" : "text-[var(--ink-2)]"
                }`}
              >
                {lvl}
              </button>
            </span>
          ))}
        </div>
      </div>

      {loading && <p className="font-label text-[var(--ink-2)] mb-2">Updating...</p>}

      {filtered.length === 0 && !loading ? (
        <p className="text-sm text-[var(--ink-2)] py-6 border-t border-[var(--rule)]">
          No active alerts for this area as of {formatTimeIST()}.
        </p>
      ) : (
        <table className={`bulletin-table ${loading ? "opacity-60" : ""}`}>
          <thead>
            <tr>
              <th>Level</th>
              <th>Advisory</th>
              <th>State</th>
              <th>Detail</th>
              <th>Issued (IST)</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((a) => {
              const lvl = normalizeLevel(a.severity);
              const sevNum = lvl === "Critical" ? 5 : lvl === "Warning" ? 3 : 1;
              return (
                <tr key={a.id}>
                  <td className={`font-label ${severityClass(sevNum)}`}>{lvl}</td>
                  <td>
                    {a.event_id ? (
                      <Link href={`/events/${a.event_id}`} className="font-semibold">
                        {a.title}
                      </Link>
                    ) : (
                      <span className="font-semibold">{a.title}</span>
                    )}
                  </td>
                  <td>{a.state ?? "—"}</td>
                  <td className="text-sm text-[var(--ink-2)]">{a.message ?? "—"}</td>
                  <td className="font-mono-tabular text-sm">{formatTimeIST(a.created_at)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </BulletinShell>
  );
}
