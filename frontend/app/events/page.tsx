"use client";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import BulletinShell from "@/components/bulletin/BulletinShell";
import AutoRefreshBadge from "@/components/ui/AutoRefreshBadge";
import { useWeatherEventStream } from "@/hooks/useWebSocket";
import { formatAge, formatTimeIST, Lang, severityWord } from "@/lib/bulletin";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const PAGE_SIZE = 15;

interface SourceBreakdown {
  citizen?: number;
  iot?: number;
  api?: number;
  social?: number;
}

interface EventRow {
  id: string;
  title: string;
  description?: string | null;
  category: string;
  state: string;
  city?: string | null;
  district?: string | null;
  latitude: number;
  longitude: number;
  severity: number;
  verification_status: string;
  credibility_score: number;
  report_count: number;
  source_count: number;
  is_active: boolean;
  is_demo?: boolean;
  source_breakdown?: SourceBreakdown;
  created_at: string;
  updated_at: string;
}

interface EventsSummary {
  total: number;
  verified: number;
  pending: number;
  rejected: number;
  demo_available: number;
}

const CATEGORIES = ["", "Rainfall", "Thunderstorm", "Flood", "Heatwave", "Fog", "DustStorm", "StrongWind"];

export default function EventsPage() {
  const [lang, setLang] = useState<Lang>("en");
  const { items: wsEvents, connected: wsConnected } = useWeatherEventStream();
  const [events, setEvents] = useState<EventRow[]>([]);
  const [summary, setSummary] = useState<EventsSummary>({
    total: 0,
    verified: 0,
    pending: 0,
    rejected: 0,
    demo_available: 0,
  });
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(1);
  const [total, setTotal] = useState(0);

  const [search, setSearch] = useState("");
  const [stateFilter, setStateFilter] = useState("");
  const [districtFilter, setDistrictFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [severityFilter, setSeverityFilter] = useState<"" | "1" | "2" | "3" | "4" | "5">("");
  const [statusFilter, setStatusFilter] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [includeDemo, setIncludeDemo] = useState(false);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchEvents = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({
        page: String(page),
        page_size: String(PAGE_SIZE),
        include_demo: String(includeDemo),
      });
      if (search.trim()) params.set("search", search.trim());
      if (stateFilter.trim()) params.set("state", stateFilter.trim());
      if (districtFilter.trim()) params.set("district", districtFilter.trim());
      if (categoryFilter) params.set("category", categoryFilter);
      if (severityFilter) params.set("severity", severityFilter);
      if (statusFilter) params.set("verification_status", statusFilter);
      if (dateFrom) params.set("date_from", dateFrom);
      if (dateTo) params.set("date_to", dateTo);

      const res = await fetch(`${API_BASE}/api/v1/weather/events?${params.toString()}`);
      if (!res.ok) throw new Error(`API error ${res.status}`);
      const data = await res.json();
      setEvents(data?.items ?? []);
      setPages(data?.pages ?? 1);
      setTotal(data?.total ?? 0);
      if (data?.summary) setSummary(data.summary);
    } catch {
      setError("Unable to load weather events from backend.");
    } finally {
      setLoading(false);
    }
  }, [page, search, stateFilter, districtFilter, categoryFilter, severityFilter, statusFilter, dateFrom, dateTo, includeDemo]);

  useEffect(() => {
    fetchEvents();
  }, [fetchEvents]);

  useEffect(() => {
    if (wsEvents.length > 0) {
      fetchEvents();
    }
  }, [wsEvents.length, fetchEvents]);

  function exportCsv() {
    if (events.length === 0) return;
    const headers = [
      "id",
      "title",
      "category",
      "severity",
      "state",
      "district",
      "verification_status",
      "credibility_score",
      "source_count",
      "report_count",
      "is_demo",
      "updated_at",
    ];
    const escapeCsv = (v: unknown) => `"${String(v ?? "").replace(/"/g, '""')}"`;
    const rows = events.map((ev) =>
      [
        ev.id,
        ev.title,
        ev.category,
        ev.severity,
        ev.state,
        ev.district ?? ev.city ?? "",
        ev.verification_status,
        ev.credibility_score,
        ev.source_count,
        ev.report_count,
        Boolean(ev.is_demo),
        ev.updated_at,
      ]
        .map(escapeCsv)
        .join(",")
    );
    const blob = new Blob([[headers.join(","), ...rows].join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `nwip_events_page${page}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }

  const latestTs = events[0]?.updated_at ?? null;
  const isStale =
    latestTs != null && Date.now() - new Date(latestTs).getTime() > 24 * 3600 * 1000;

  return (
    <BulletinShell issuedAt={latestTs} lang={lang} onLangChange={setLang}>
      <div className="space-y-4">
        {/* Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-semibold text-slate-900 dark:text-white">
              {lang === "hi" ? "मौसम घटनाएँ" : "Weather Events"}
            </h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              {lang === "hi"
                ? "भारत भर में सत्यापित और विचाराधीन मौसम घटनाएँ।"
                : "Verified, pending, and flagged weather incidents across India."}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <AutoRefreshBadge intervalSeconds={60} onRefresh={fetchEvents} />
            <span
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 text-xs font-mono rounded-md border ${
                wsConnected
                  ? "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800"
                  : "bg-slate-100 text-slate-600 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700"
              }`}
            >
              <span className={`w-2 h-2 rounded-full ${wsConnected ? "bg-emerald-500" : "bg-slate-400"}`} />
              {wsConnected ? "Live WS Connected" : "Auto-refresh 60s"}
            </span>

            <label className="inline-flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-medium rounded-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-200 cursor-pointer">
              <input
                type="checkbox"
                checked={includeDemo}
                onChange={(e) => {
                  setIncludeDemo(e.target.checked);
                  setPage(1);
                }}
                className="rounded border-slate-300"
              />
              <span>Demo Mode ({summary.demo_available})</span>
            </label>

            <button
              type="button"
              onClick={exportCsv}
              disabled={events.length === 0}
              className="px-3 py-1.5 text-xs font-medium rounded-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 disabled:opacity-40"
            >
              Export CSV
            </button>
          </div>
        </div>

        {/* Summary Counts */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md px-4 py-3">
            <div className="text-[11px] font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">Total Events</div>
            <div className="text-xl font-semibold font-mono text-slate-900 dark:text-white mt-0.5">{summary.total}</div>
          </div>
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md px-4 py-3">
            <div className="text-[11px] font-medium uppercase tracking-wider text-emerald-700 dark:text-emerald-400">Verified</div>
            <div className="text-xl font-semibold font-mono text-emerald-700 dark:text-emerald-400 mt-0.5">{summary.verified}</div>
          </div>
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md px-4 py-3">
            <div className="text-[11px] font-medium uppercase tracking-wider text-amber-700 dark:text-amber-400">Pending</div>
            <div className="text-xl font-semibold font-mono text-amber-700 dark:text-amber-400 mt-0.5">{summary.pending}</div>
          </div>
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md px-4 py-3">
            <div className="text-[11px] font-medium uppercase tracking-wider text-red-700 dark:text-red-400">Rejected / Flagged</div>
            <div className="text-xl font-semibold font-mono text-red-700 dark:text-red-400 mt-0.5">{summary.rejected}</div>
          </div>
        </div>

        {/* Demo Mode / Stale Data Notices */}
        {includeDemo && (
          <div className="px-3 py-2 text-xs rounded-md border border-amber-200 bg-amber-50 text-amber-900 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-200">
            <strong>Demo Mode Active:</strong> Entries prefixed with <span className="font-mono">[DEMO]</span> are seeded synthetic incidents, not live observations.
          </div>
        )}
        {isStale && !loading && (
          <div className="px-3 py-2 text-xs rounded-md border border-slate-200 bg-slate-100 text-slate-700 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300">
            Latest listed event was updated {formatAge(latestTs)} ({formatTimeIST(latestTs)} IST).
          </div>
        )}

        {/* Filters */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md p-3 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-7 gap-2">
          <input
            type="search"
            aria-label="Search events"
            placeholder="Search headline..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            className="px-2.5 py-1.5 text-xs rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100"
          />
          <input
            type="text"
            aria-label="Filter by state"
            placeholder="State (e.g. Maharashtra)"
            value={stateFilter}
            onChange={(e) => {
              setStateFilter(e.target.value);
              setPage(1);
            }}
            className="px-2.5 py-1.5 text-xs rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100"
          />
          <input
            type="text"
            aria-label="Filter by district"
            placeholder="District / City"
            value={districtFilter}
            onChange={(e) => {
              setDistrictFilter(e.target.value);
              setPage(1);
            }}
            className="px-2.5 py-1.5 text-xs rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100"
          />
          <select
            aria-label="Filter by category"
            value={categoryFilter}
            onChange={(e) => {
              setCategoryFilter(e.target.value);
              setPage(1);
            }}
            className="px-2.5 py-1.5 text-xs rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100"
          >
            <option value="">All Categories</option>
            {CATEGORIES.filter(Boolean).map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
          <select
            aria-label="Filter by severity"
            value={severityFilter}
            onChange={(e) => {
              setSeverityFilter(e.target.value as "" | "1" | "2" | "3" | "4" | "5");
              setPage(1);
            }}
            className="px-2.5 py-1.5 text-xs rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100"
          >
            <option value="">All Severities</option>
            <option value="5">5 - Extreme (Critical)</option>
            <option value="4">4 - High (Critical)</option>
            <option value="3">3 - Moderate (Warning)</option>
            <option value="2">2 - Low (Watch)</option>
            <option value="1">1 - Advisory (Watch)</option>
          </select>
          <select
            aria-label="Filter by verification status"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
            className="px-2.5 py-1.5 text-xs rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100"
          >
            <option value="">All Statuses</option>
            <option value="accepted">Verified</option>
            <option value="pending">Pending</option>
            <option value="flagged">Flagged</option>
            <option value="rejected">Rejected</option>
          </select>
          <div className="flex items-center gap-1">
            <input
              type="date"
              aria-label="Date from"
              value={dateFrom}
              onChange={(e) => {
                setDateFrom(e.target.value);
                setPage(1);
              }}
              className="w-full px-1.5 py-1.5 text-[11px] rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100"
            />
            <input
              type="date"
              aria-label="Date to"
              value={dateTo}
              onChange={(e) => {
                setDateTo(e.target.value);
                setPage(1);
              }}
              className="w-full px-1.5 py-1.5 text-[11px] rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100"
            />
          </div>
        </div>

        {/* Data Table */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md overflow-hidden">
          {loading ? (
            <div className="p-6 space-y-3 animate-pulse">
              {[0, 1, 2, 3].map((i) => (
                <div key={i} className="h-10 bg-slate-100 dark:bg-slate-800 rounded" />
              ))}
            </div>
          ) : error ? (
            <p role="alert" className="p-6 text-sm text-red-600 dark:text-red-400">{error}</p>
          ) : events.length === 0 ? (
            <div className="p-6 text-sm text-slate-500 dark:text-slate-400 flex flex-wrap items-center justify-between gap-3">
              <span>
                No weather events match these filters{!includeDemo && summary.demo_available > 0 ? " in live mode." : "."}
              </span>
              {!includeDemo && summary.demo_available > 0 && (
                <button
                  type="button"
                  onClick={() => setIncludeDemo(true)}
                  className="px-3 py-1.5 text-xs font-medium rounded border border-amber-300 bg-amber-50 text-amber-800 dark:border-amber-700 dark:bg-amber-950/60 dark:text-amber-300"
                >
                  Show {summary.demo_available} Demo Event(s)
                </button>
              )}
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-slate-800 text-xs font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    <th scope="col" className="py-3 px-4">Level</th>
                    <th scope="col" className="py-3 px-4">Category</th>
                    <th scope="col" className="py-3 px-4">Event</th>
                    <th scope="col" className="py-3 px-4">Location</th>
                    <th scope="col" className="py-3 px-4">Sources</th>
                    <th scope="col" className="py-3 px-4">Confidence</th>
                    <th scope="col" className="py-3 px-4">Status</th>
                    <th scope="col" className="py-3 px-4">Updated</th>
                    <th scope="col" className="py-3 px-4">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {events.map((ev) => {
                    const lvl = severityWord(ev.severity);
                    const chip =
                      lvl === "Critical"
                        ? "bg-red-50 text-red-700 border-red-200 dark:bg-red-950/50 dark:text-red-300 dark:border-red-800"
                        : lvl === "Warning"
                        ? "bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800"
                        : "bg-blue-50 text-[#1d4ed8] border-blue-200 dark:bg-blue-950/50 dark:text-blue-300 dark:border-blue-800";
                    const pct = Math.round(ev.credibility_score * 100);
                    const sb = ev.source_breakdown ?? {};
                    const distName = ev.district ?? ev.city ?? "";
                    const mapHref = `/map?state=${encodeURIComponent(ev.state)}${distName ? `&district=${encodeURIComponent(distName)}` : ""}`;

                    return (
                      <tr key={ev.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/50">
                        <td className="py-3 px-4">
                          <span className={`inline-flex px-2 py-0.5 text-xs font-medium rounded-md border ${chip}`}>{lvl}</span>
                        </td>
                        <td className="py-3 px-4 text-sm text-slate-700 dark:text-slate-300">{ev.category}</td>
                        <td className="py-3 px-4">
                          <Link href={`/events/${ev.id}`} className="text-sm font-medium text-slate-900 dark:text-slate-100 hover:text-[#1d4ed8] hover:underline block">
                            {ev.title}
                          </Link>
                          {ev.is_demo && (
                            <span className="inline-block mt-0.5 px-1.5 py-0.5 text-[10px] font-mono rounded bg-amber-50 text-amber-800 border border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800">
                              DEMO / SYNTHETIC
                            </span>
                          )}
                        </td>
                        <td className="py-3 px-4 text-sm text-slate-600 dark:text-slate-400">
                          {distName ? `${distName}, ` : ""}{ev.state}
                        </td>
                        <td className="py-3 px-4 text-xs font-mono text-slate-600 dark:text-slate-300 whitespace-nowrap">
                          <div>{ev.source_count} src · {ev.report_count} rpt</div>
                          <div className="text-[10px] text-slate-400">
                            C:{sb.citizen ?? 0} · IoT:{sb.iot ?? 0} · API:{sb.api ?? 0}
                          </div>
                        </td>
                        <td className="py-3 px-4">
                          <div className="flex items-center gap-2">
                            <div className="w-16 h-1.5 bg-slate-200 dark:bg-slate-700 rounded-full overflow-hidden">
                              <div
                                className={`h-full ${pct >= 65 ? "bg-emerald-600" : pct >= 35 ? "bg-amber-500" : "bg-red-600"}`}
                                style={{ width: `${pct}%` }}
                              />
                            </div>
                            <span className="font-mono text-xs text-slate-700 dark:text-slate-300">{pct}%</span>
                          </div>
                        </td>
                        <td className="py-3 px-4 font-mono text-xs uppercase text-slate-700 dark:text-slate-300">
                          {ev.verification_status}
                        </td>
                        <td className="py-3 px-4 font-mono text-xs text-slate-500 whitespace-nowrap">
                          {formatTimeIST(ev.updated_at)} IST
                        </td>
                        <td className="py-3 px-4 whitespace-nowrap text-xs font-medium space-x-3">
                          <Link href={mapHref} className="text-[#1d4ed8] dark:text-blue-400 hover:underline">
                            View on Map
                          </Link>
                          <Link href={`/events/${ev.id}`} className="text-slate-600 dark:text-slate-300 hover:underline">
                            Details
                          </Link>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Pagination */}
        <div className="flex items-center justify-between text-xs text-slate-600 dark:text-slate-400">
          <span className="font-mono">
            Showing {events.length} of {total} matching event(s)
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="px-2.5 py-1 rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 disabled:opacity-40"
            >
              Prev
            </button>
            <span className="font-mono">Page {page} / {pages}</span>
            <button
              type="button"
              disabled={page >= pages}
              onClick={() => setPage((p) => Math.min(pages, p + 1))}
              className="px-2.5 py-1 rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </div>
      </div>
    </BulletinShell>
  );
}
