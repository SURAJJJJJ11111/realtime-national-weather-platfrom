"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import BulletinShell from "@/components/bulletin/BulletinShell";
import { formatTimeIST, severityClass, severityWord } from "@/lib/bulletin";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

interface EventRow {
  id: string;
  title: string;
  category: string;
  state: string;
  city?: string | null;
  latitude: number;
  longitude: number;
  severity: number;
  verification_status: string;
  credibility_score: number;
  report_count: number;
  source_count: number;
  updated_at: string;
}

const LEVELS = ["All", "Watch", "Warning", "Critical"] as const;

export default function EventsPage() {
  const [events, setEvents] = useState<EventRow[]>([]);
  const [filter, setFilter] = useState<(typeof LEVELS)[number]>("All");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch(`${API_BASE}/api/v1/weather/events?page_size=200`)
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (data?.items) setEvents(data.items);
      })
      .finally(() => setLoading(false));
  }, []);

  const filtered = events.filter((e) => {
    if (filter === "All") return true;
    return severityWord(e.severity) === filter;
  });

  return (
    <BulletinShell issuedAt={events[0]?.updated_at}>
      <div className="section-rule mb-4 flex flex-col sm:flex-row sm:items-end justify-between gap-3">
        <div>
          <span className="font-label text-[var(--ink-2)] block">Bulletin Register</span>
          <h1 className="text-2xl font-semibold">Weather Events</h1>
        </div>

        {/* Plain row of text toggles (no dropdown pills) */}
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 font-label" role="group" aria-label="Filter by severity">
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
          No active events for this area as of {formatTimeIST()}.
        </p>
      ) : (
        <>
          <div className={`hidden md:block overflow-x-auto ${loading ? "opacity-60" : ""}`}>
            <table className="bulletin-table">
              <thead>
                <tr>
                  <th>Level</th>
                  <th>Category</th>
                  <th>Headline</th>
                  <th>Area</th>
                  <th>Coords<sup>1</sup></th>
                  <th>Sources</th>
                  <th>Score</th>
                  <th>Updated (IST)</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((ev) => (
                  <tr key={ev.id}>
                    <td className={`font-label ${severityClass(ev.severity)}`}>{severityWord(ev.severity)}</td>
                    <td className="font-label">{ev.category}</td>
                    <td>
                      <Link href={`/events/${ev.id}`} className="font-semibold">
                        {ev.title}
                      </Link>
                    </td>
                    <td>{ev.city ? `${ev.city}, ` : ""}{ev.state}</td>
                    <td className="font-mono-tabular text-xs">
                      {ev.latitude.toFixed(2)}, {ev.longitude.toFixed(2)}
                    </td>
                    <td className="font-mono-tabular text-sm">{ev.source_count} / {ev.report_count}</td>
                    <td className="font-mono-tabular text-sm">{Math.round(ev.credibility_score * 100)}%</td>
                    <td className="font-mono-tabular text-sm">{formatTimeIST(ev.updated_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <dl className="md:hidden divide-y divide-[var(--rule-muted)] border-t border-b border-[var(--rule)]">
            {filtered.map((ev) => (
              <div key={ev.id} className="py-3">
                <dt>
                  <span className={`font-label mr-2 ${severityClass(ev.severity)}`}>{severityWord(ev.severity)}</span>
                  <Link href={`/events/${ev.id}`} className="font-semibold">{ev.title}</Link>
                </dt>
                <dd className="font-mono-tabular text-xs text-[var(--ink-2)] mt-1">
                  {ev.category} · {ev.city ? `${ev.city}, ` : ""}{ev.state} · {formatTimeIST(ev.updated_at)} IST
                </dd>
              </div>
            ))}
          </dl>
        </>
      )}
    </BulletinShell>
  );
}
