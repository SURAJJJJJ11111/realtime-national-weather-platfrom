"use client";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import BulletinShell from "@/components/bulletin/BulletinShell";
import AutoRefreshBadge from "@/components/ui/AutoRefreshBadge";
import { useAlertStream } from "@/hooks/useWebSocket";
import { formatDateBulletin, formatTimeIST, Lang } from "@/lib/bulletin";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

type AlertLevel = "Critical" | "Warning" | "Watch";
type StatusFilter = "active" | "expired" | "all";
type SeverityFilter = "All" | AlertLevel;

interface AlertCardItem {
  id: string;
  event_id?: string | null;
  title: string;
  message: string;
  severity: string;
  level: AlertLevel;
  state?: string | null;
  district?: string | null;
  is_active: boolean;
  is_expired: boolean;
  is_demo: boolean;
  source_type: "official_imd" | "platform_advisory" | "demo";
  issued_by?: string;
  data_source?: string;
  created_at?: string | null;
  expires_at?: string | null;
}

interface AlertCounts {
  critical: number;
  warning: number;
  watch: number;
  active: number;
  expired: number;
  total: number;
  demo_available: number;
}

function normalizeLevel(sev: string): AlertLevel {
  const s = sev.toLowerCase();
  if (s === "critical") return "Critical";
  if (s === "high" || s === "warning") return "Warning";
  return "Watch";
}

function sourceLabel(src: AlertCardItem["source_type"]): { text: string; cls: string } {
  if (src === "official_imd") {
    return {
      text: "Official IMD Warning",
      cls: "bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800",
    };
  }
  if (src === "demo") {
    return {
      text: "Demo / Simulated",
      cls: "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800",
    };
  }
  return {
    text: "Platform Advisory",
    cls: "bg-blue-50 text-[#1d4ed8] border-blue-200 dark:bg-blue-950/50 dark:text-blue-300 dark:border-blue-800",
  };
}

export default function AlertsPage() {
  const [lang, setLang] = useState<Lang>("en");
  const { items: wsAlerts, connected: wsConnected } = useAlertStream();
  const [alerts, setAlerts] = useState<AlertCardItem[]>([]);
  const [counts, setCounts] = useState<AlertCounts>({
    critical: 0,
    warning: 0,
    watch: 0,
    active: 0,
    expired: 0,
    total: 0,
    demo_available: 0,
  });
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("active");
  const [severityFilter, setSeverityFilter] = useState<SeverityFilter>("All");
  const [includeDemo, setIncludeDemo] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAlerts = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({
        status: statusFilter,
        include_demo: String(includeDemo),
      });
      if (severityFilter !== "All") params.set("severity", severityFilter);
      const res = await fetch(`${API_BASE}/api/v1/weather/alerts?${params.toString()}`);
      if (!res.ok) throw new Error(`API error ${res.status}`);
      const data = await res.json();
      setAlerts(data?.items ?? []);
      if (data?.counts) setCounts(data.counts);
    } catch {
      setError("Unable to load weather alerts from backend.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter, severityFilter, includeDemo]);

  useEffect(() => {
    loadAlerts();
  }, [loadAlerts]);

  useEffect(() => {
    if (wsAlerts.length > 0) {
      loadAlerts();
    }
  }, [wsAlerts.length, loadAlerts]);

  const wsMapped: AlertCardItem[] = wsAlerts.map((a) => ({
    id: `ws-${a.id}`,
    event_id: null,
    title: a.title,
    message: a.message,
    severity: a.severity,
    level: normalizeLevel(a.severity),
    state: a.state,
    district: null,
    is_active: true,
    is_expired: false,
    is_demo: a.title.toUpperCase().startsWith("[DEMO]"),
    source_type: a.title.toUpperCase().startsWith("[DEMO]") ? "demo" : "platform_advisory",
    created_at: a.created_at,
    expires_at: null,
  }));

  const seenKeys = new Set(alerts.map((a) => `${a.title}|${a.state ?? ""}`));
  const combined = [
    ...wsMapped.filter(
      (w) =>
        (includeDemo || !w.is_demo) &&
        (severityFilter === "All" || w.level === severityFilter) &&
        !seenKeys.has(`${w.title}|${w.state ?? ""}`)
    ),
    ...alerts,
  ];

  return (
    <BulletinShell issuedAt={combined[0]?.created_at} lang={lang} onLangChange={setLang}>
      <div className="space-y-4">
        {/* Header + Live WebSocket Status */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-semibold text-slate-900 dark:text-white">
              {lang === "hi" ? "मौसम चेतावनियाँ" : "Weather Alerts & Advisories"}
            </h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              {lang === "hi"
                ? "आधिकारिक और मंच-जनित मौसम चेतावनियाँ।"
                : "Threshold-validated platform advisories and official warnings."}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <AutoRefreshBadge intervalSeconds={60} onRefresh={loadAlerts} />
            <span
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 text-xs font-mono rounded-md border ${
                wsConnected
                  ? "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800"
                  : "bg-slate-100 text-slate-600 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700"
              }`}
            >
              <span className={`w-2 h-2 rounded-full ${wsConnected ? "bg-emerald-500" : "bg-slate-400"}`} />
              {wsConnected ? "Live WS Connected" : "WS Reconnecting"}
            </span>

            <label className="inline-flex items-center gap-1.5 px-2.5 py-1 text-xs font-medium rounded-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-200 cursor-pointer">
              <input
                type="checkbox"
                checked={includeDemo}
                onChange={(e) => setIncludeDemo(e.target.checked)}
                className="rounded border-slate-300"
              />
              <span>Demo Mode ({counts.demo_available})</span>
            </label>
          </div>
        </div>

        {/* Summary Counts */}
        <div className="grid grid-cols-3 sm:grid-cols-5 gap-3">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md px-3.5 py-2.5">
            <div className="text-[11px] font-medium uppercase tracking-wider text-red-700 dark:text-red-400">Critical</div>
            <div className="text-xl font-semibold font-mono text-red-700 dark:text-red-400">{counts.critical}</div>
          </div>
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md px-3.5 py-2.5">
            <div className="text-[11px] font-medium uppercase tracking-wider text-amber-700 dark:text-amber-400">Warning</div>
            <div className="text-xl font-semibold font-mono text-amber-700 dark:text-amber-400">{counts.warning}</div>
          </div>
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md px-3.5 py-2.5">
            <div className="text-[11px] font-medium uppercase tracking-wider text-[#1d4ed8] dark:text-blue-400">Watch</div>
            <div className="text-xl font-semibold font-mono text-[#1d4ed8] dark:text-blue-400">{counts.watch}</div>
          </div>
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md px-3.5 py-2.5">
            <div className="text-[11px] font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">Active</div>
            <div className="text-xl font-semibold font-mono text-slate-900 dark:text-white">{counts.active}</div>
          </div>
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md px-3.5 py-2.5">
            <div className="text-[11px] font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">Expired</div>
            <div className="text-xl font-semibold font-mono text-slate-600 dark:text-slate-300">{counts.expired}</div>
          </div>
        </div>

        {/* Active/Expired & Severity Filter Controls */}
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="inline-flex rounded-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 p-0.5" role="group" aria-label="Alert lifecycle filter">
            {(["active", "expired", "all"] as const).map((st) => (
              <button
                key={st}
                type="button"
                onClick={() => setStatusFilter(st)}
                className={`px-3 py-1 text-xs font-medium rounded capitalize transition-colors ${
                  statusFilter === st ? "bg-[#1d4ed8] text-white" : "text-slate-600 dark:text-slate-300"
                }`}
              >
                {st}
              </button>
            ))}
          </div>

          <div className="inline-flex rounded-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 p-0.5" role="group" aria-label="Alert severity filter">
            {(["All", "Critical", "Warning", "Watch"] as const).map((lvl) => (
              <button
                key={lvl}
                type="button"
                onClick={() => setSeverityFilter(lvl)}
                className={`px-3 py-1 text-xs font-medium rounded transition-colors ${
                  severityFilter === lvl ? "bg-[#1d4ed8] text-white" : "text-slate-600 dark:text-slate-300"
                }`}
              >
                {lvl}
              </button>
            ))}
          </div>
        </div>

        {/* Alert Cards */}
        {loading ? (
          <div className="space-y-3 animate-pulse">
            {[0, 1, 2].map((i) => (
              <div key={i} className="h-24 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md" />
            ))}
          </div>
        ) : error ? (
          <p role="alert" className="p-4 text-sm text-red-600 dark:text-red-400 bg-white dark:bg-slate-900 border border-red-200 dark:border-red-800 rounded-md">
            {error}
          </p>
        ) : combined.length === 0 ? (
          <div className="p-6 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md flex flex-wrap items-center justify-between gap-3 text-sm text-slate-500 dark:text-slate-400">
            <span>
              No {statusFilter === "all" ? "" : statusFilter} weather alerts at this time ({formatTimeIST()} IST).
            </span>
            {!includeDemo && counts.demo_available > 0 && (
              <button
                type="button"
                onClick={() => setIncludeDemo(true)}
                className="px-3 py-1.5 text-xs font-medium rounded border border-amber-300 bg-amber-50 text-amber-800 dark:border-amber-700 dark:bg-amber-950/60 dark:text-amber-300"
              >
                Show {counts.demo_available} Demo Alert(s)
              </button>
            )}
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-3">
            {combined.map((a) => {
              const borderAccent =
                a.level === "Critical"
                  ? "border-l-4 border-l-red-600"
                  : a.level === "Warning"
                  ? "border-l-4 border-l-amber-500"
                  : "border-l-4 border-l-[#1d4ed8]";
              const sevChip =
                a.level === "Critical"
                  ? "bg-red-50 text-red-700 border-red-200 dark:bg-red-950/50 dark:text-red-300 dark:border-red-800"
                  : a.level === "Warning"
                  ? "bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800"
                  : "bg-blue-50 text-[#1d4ed8] border-blue-200 dark:bg-blue-950/50 dark:text-blue-300 dark:border-blue-800";
              const srcBadge = sourceLabel(a.source_type);
              const loc = [a.district, a.state].filter(Boolean).join(", ") || "India";
              const mapHref = a.state
                ? `/map?state=${encodeURIComponent(a.state)}${a.district ? `&district=${encodeURIComponent(a.district)}` : ""}`
                : "/map";

              return (
                <article
                  key={a.id}
                  className={`bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 ${borderAccent} rounded-md p-4 space-y-2.5`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className={`inline-flex px-2 py-0.5 text-xs font-medium rounded border ${sevChip}`}>
                        {a.level}
                      </span>
                      <span className={`inline-flex px-2 py-0.5 text-[11px] font-medium rounded border ${srcBadge.cls}`}>
                        {srcBadge.text}
                      </span>
                      {a.is_expired && (
                        <span className="inline-flex px-2 py-0.5 text-[11px] font-mono rounded bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400">
                          EXPIRED
                        </span>
                      )}
                    </div>
                    <span className="font-mono text-xs text-slate-500 dark:text-slate-400">
                      {loc}
                    </span>
                  </div>

                  <div>
                    <h2 className="text-sm font-semibold text-slate-900 dark:text-white">{a.title}</h2>
                    <p className="text-xs text-slate-600 dark:text-slate-300 mt-1">{a.message}</p>
                    <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1.5">
                      <span className="font-medium text-slate-700 dark:text-slate-300">Issued by:</span>{" "}
                      {a.issued_by ?? (a.source_type === "official_imd" ? "India Meteorological Department (IMD)" : a.source_type === "demo" ? "NWIP Demo Seeder" : "NWIP Automated Advisory Engine")}
                      {" · "}
                      <span className="font-medium text-slate-700 dark:text-slate-300">Source:</span>{" "}
                      {a.data_source ?? (a.source_type === "official_imd" ? "Official IMD Warning Feed" : a.source_type === "demo" ? "Synthetic Demo Dataset" : "Live OpenWeatherMap API")}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-100 dark:border-slate-800 text-xs">
                    <div className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                      Issued: {a.created_at ? `${formatDateBulletin(a.created_at)} ${formatTimeIST(a.created_at)} IST` : "—"}
                      {a.expires_at ? ` · Expires: ${formatDateBulletin(a.expires_at)} ${formatTimeIST(a.expires_at)} IST` : ""}
                    </div>
                    <div className="flex items-center gap-3 font-medium">
                      <Link href={mapHref} className="text-[#1d4ed8] dark:text-blue-400 hover:underline">
                        View on Map
                      </Link>
                      {a.event_id && (
                        <Link href={`/events/${a.event_id}`} className="text-slate-700 dark:text-slate-300 hover:underline">
                          Alert Details
                        </Link>
                      )}
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </div>
    </BulletinShell>
  );
}
