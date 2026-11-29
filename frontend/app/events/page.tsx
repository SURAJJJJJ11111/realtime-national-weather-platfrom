"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import BulletinShell from "@/components/bulletin/BulletinShell";
import { formatTimeIST, severityWord } from "@/lib/bulletin";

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
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch(`${API_BASE}/api/v1/weather/events?page_size=200`)
      .then((r) => {
        if (!r.ok) throw new Error(`API error ${r.status}`);
        return r.json();
      })
      .then((data) => {
        if (data?.items) setEvents(data.items);
      })
      .catch(() => setError("Unable to load weather events."))
      .finally(() => setLoading(false));
  }, []);

  const filtered = events.filter((e) => (filter === "All" ? true : severityWord(e.severity) === filter));

  return (
    <BulletinShell issuedAt={events[0]?.updated_at}>
      <div className="space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-semibold text-slate-900 dark:text-white">Weather Events</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              Verified and consolidated incidents across India.
            </p>
          </div>
          <div className="inline-flex rounded-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 p-0.5" role="group" aria-label="Filter by severity">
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
              {[0, 1, 2, 3].map((i) => (
                <div key={i} className="h-10 bg-slate-100 dark:bg-slate-800 rounded" />
              ))}
            </div>
          ) : error ? (
            <p role="alert" className="p-6 text-sm text-red-600 dark:text-red-400">{error}</p>
          ) : filtered.length === 0 ? (
            <p className="p-6 text-sm text-slate-500 dark:text-slate-400">
              No active events for this filter as of {formatTimeIST()} IST.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-slate-800 text-xs font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    <th scope="col" className="py-3 px-4">Level</th>
                    <th scope="col" className="py-3 px-4">Category</th>
                    <th scope="col" className="py-3 px-4">Headline</th>
                    <th scope="col" className="py-3 px-4">Area</th>
                    <th scope="col" className="py-3 px-4">Coords</th>
                    <th scope="col" className="py-3 px-4">Sources</th>
                    <th scope="col" className="py-3 px-4">Score</th>
                    <th scope="col" className="py-3 px-4">Updated</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {filtered.map((ev) => {
                    const lvl = severityWord(ev.severity);
                    const chip =
                      lvl === "Critical"
                        ? "bg-red-50 text-red-700 border-red-200 dark:bg-red-950/50 dark:text-red-300 dark:border-red-800"
                        : lvl === "Warning"
                        ? "bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800"
                        : "bg-blue-50 text-[#1d4ed8] border-blue-200 dark:bg-blue-950/50 dark:text-blue-300 dark:border-blue-800";
                    return (
                      <tr key={ev.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/50">
                        <td className="py-3 px-4">
                          <span className={`inline-flex px-2 py-0.5 text-xs font-medium rounded-md border ${chip}`}>{lvl}</span>
                        </td>
                        <td className="py-3 px-4 text-sm text-slate-700 dark:text-slate-300">{ev.category}</td>
                        <td className="py-3 px-4">
                          <Link href={`/events/${ev.id}`} className="text-sm font-medium text-slate-900 dark:text-slate-100 hover:text-[#1d4ed8] hover:underline">
                            {ev.title}
                          </Link>
                        </td>
                        <td className="py-3 px-4 text-sm text-slate-600 dark:text-slate-400">
                          {ev.city ? `${ev.city}, ` : ""}{ev.state}
                        </td>
                        <td className="py-3 px-4 font-mono text-xs text-slate-500">
                          {ev.latitude.toFixed(2)}, {ev.longitude.toFixed(2)}
                        </td>
                        <td className="py-3 px-4 font-mono text-sm text-slate-700 dark:text-slate-300">
                          {ev.source_count} / {ev.report_count}
                        </td>
                        <td className="py-3 px-4 font-mono text-sm text-slate-700 dark:text-slate-300">
                          {Math.round(ev.credibility_score * 100)}%
                        </td>
                        <td className="py-3 px-4 font-mono text-xs text-slate-500">
                          {formatTimeIST(ev.updated_at)} IST
                        </td>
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
