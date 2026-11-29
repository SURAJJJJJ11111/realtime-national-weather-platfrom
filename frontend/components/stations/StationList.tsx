"use client";
import React, { useMemo, useState } from "react";

export interface StationItem {
  id: string;
  name: string;
  state: string;
  city?: string | null;
  latitude: number | null;
  longitude: number | null;
  status: string;
  is_simulated: boolean;
  last_seen?: string | null;
}

interface StationListProps {
  stations: StationItem[];
  loading: boolean;
  error: string | null;
  onRetry?: () => void;
  selectedId?: string;
  onSelect?: (id: string) => void;
}

type SourceFilter = "all" | "live" | "simulated";

function getMinutesAgo(iso?: string | null): number | null {
  if (!iso) return null;
  const ts = new Date(iso).getTime();
  if (Number.isNaN(ts)) return null;
  return Math.max(0, Math.floor((Date.now() - ts) / 60000));
}

function formatRelativeAge(mins: number | null): string {
  if (mins === null) return "—";
  if (mins < 1) return "<1m ago";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 48) return `${hrs}h ${mins % 60}m ago`;
  return `${Math.floor(hrs / 24)}d ago`;
}

function getFreshnessIndicator(mins: number | null): {
  dotClass: string;
  label: string;
} {
  if (mins === null || mins > 60) {
    return {
      dotClass: "bg-slate-400 dark:bg-slate-500",
      label: mins === null ? "Offline: no timestamp" : "Offline: last seen over 60 minutes ago",
    };
  }
  if (mins < 5) {
    return {
      dotClass: "bg-emerald-500",
      label: "Online: last seen under 5 minutes ago",
    };
  }
  return {
    dotClass: "bg-amber-500",
    label: "Delayed: last seen 5 to 60 minutes ago",
  };
}

function formatCoords(lat: number | null, lon: number | null): string {
  if (lat === null || lon === null) return "—";
  const ns = lat >= 0 ? "N" : "S";
  const ew = lon >= 0 ? "E" : "W";
  return `${Math.abs(lat).toFixed(2)}°${ns}, ${Math.abs(lon).toFixed(2)}°${ew}`;
}

function statusChipClass(status: string): string {
  const s = status.toLowerCase();
  if (s === "active") {
    return "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800";
  }
  if (s === "maintenance") {
    return "bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800";
  }
  return "bg-slate-100 text-slate-600 border-slate-200 dark:bg-slate-800 dark:text-slate-400 dark:border-slate-700";
}

function StationTableGroup({
  stations,
  selectedId,
  onSelect,
}: {
  stations: StationItem[];
  selectedId?: string;
  onSelect?: (id: string) => void;
}) {
  return (
    <>
      {/* Desktop semantic table */}
      <div className="hidden sm:block overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="border-b border-slate-200 dark:border-slate-800 text-xs font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
              <th scope="col" className="py-3 px-4">Station ID</th>
              <th scope="col" className="py-3 px-4">Location</th>
              <th scope="col" className="py-3 px-4">Source</th>
              <th scope="col" className="py-3 px-4">Last Seen</th>
              <th scope="col" className="py-3 px-4">Status</th>
              {onSelect && <th scope="col" className="py-3 px-4 text-right">Action</th>}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
            {stations.map((s) => {
              const mins = getMinutesAgo(s.last_seen);
              const freshness = getFreshnessIndicator(mins);
              const isSelected = selectedId === s.id;
              return (
                <tr
                  key={s.id}
                  className={`transition-colors hover:bg-slate-50 dark:hover:bg-slate-800/50 ${
                    isSelected ? "bg-blue-50/60 dark:bg-blue-950/30" : ""
                  }`}
                >
                  <td className="py-3.5 px-4 font-mono text-sm font-medium text-slate-900 dark:text-slate-100 whitespace-nowrap">
                    {s.id}
                  </td>
                  <td className="py-3.5 px-4">
                    <div className="text-sm font-medium text-slate-900 dark:text-slate-100">
                      {s.city || s.name || "—"}
                    </div>
                    <div className="text-xs text-slate-500 dark:text-slate-400">
                      {s.state || "—"}
                      <span className="mx-1.5 text-slate-300 dark:text-slate-600">·</span>
                      <span className="font-mono text-slate-400 dark:text-slate-500">
                        {formatCoords(s.latitude, s.longitude)}
                      </span>
                    </div>
                  </td>
                  <td className="py-3.5 px-4 whitespace-nowrap">
                    {s.is_simulated ? (
                      <span className="inline-flex items-center px-2 py-0.5 text-[11px] font-medium uppercase tracking-wide rounded-md border bg-slate-100 text-slate-600 border-slate-200 dark:bg-slate-800 dark:text-slate-400 dark:border-slate-700">
                        SIM
                      </span>
                    ) : (
                      <span className="inline-flex items-center px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide rounded-md border bg-blue-50 text-[#1d4ed8] border-blue-200 dark:bg-blue-950/60 dark:text-blue-300 dark:border-blue-800">
                        LIVE
                      </span>
                    )}
                  </td>
                  <td className="py-3.5 px-4 whitespace-nowrap">
                    <div className="inline-flex items-center gap-2 text-sm font-mono text-slate-700 dark:text-slate-300">
                      <span
                        className={`inline-block w-2 h-2 rounded-full shrink-0 ${freshness.dotClass}`}
                        role="img"
                        aria-label={freshness.label}
                        title={freshness.label}
                      />
                      <span>{formatRelativeAge(mins)}</span>
                    </div>
                  </td>
                  <td className="py-3.5 px-4 whitespace-nowrap">
                    <span
                      className={`inline-flex items-center px-2.5 py-0.5 text-xs font-medium rounded-md border capitalize ${statusChipClass(
                        s.status
                      )}`}
                    >
                      {s.status || "—"}
                    </span>
                  </td>
                  {onSelect && (
                    <td className="py-3.5 px-4 text-right whitespace-nowrap">
                      <button
                        type="button"
                        onClick={() => onSelect(s.id)}
                        className={`text-xs font-medium px-2.5 py-1 rounded-md border transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1d4ed8] focus-visible:ring-offset-2 ${
                          isSelected
                            ? "bg-[#1d4ed8] text-white border-[#1d4ed8]"
                            : "bg-white text-slate-700 border-slate-200 hover:bg-slate-50 dark:bg-slate-900 dark:text-slate-200 dark:border-slate-700 dark:hover:bg-slate-800"
                        }`}
                      >
                        {isSelected ? "Viewing" : "Inspect"}
                      </button>
                    </td>
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Mobile cards under 640px */}
      <div className="sm:hidden divide-y divide-slate-200 dark:divide-slate-800">
        {stations.map((s) => {
          const mins = getMinutesAgo(s.last_seen);
          const freshness = getFreshnessIndicator(mins);
          const isSelected = selectedId === s.id;
          return (
            <div key={s.id} className="p-4 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-sm font-semibold text-slate-900 dark:text-slate-100">
                    {s.id}
                  </span>
                  {s.is_simulated ? (
                    <span className="inline-flex items-center px-2 py-0.5 text-[11px] font-medium uppercase rounded-md border bg-slate-100 text-slate-600 border-slate-200 dark:bg-slate-800 dark:text-slate-400 dark:border-slate-700">
                      SIM
                    </span>
                  ) : (
                    <span className="inline-flex items-center px-2 py-0.5 text-[11px] font-semibold uppercase rounded-md border bg-blue-50 text-[#1d4ed8] border-blue-200 dark:bg-blue-950/60 dark:text-blue-300 dark:border-blue-800">
                      LIVE
                    </span>
                  )}
                </div>
                <span
                  className={`inline-flex items-center px-2 py-0.5 text-xs font-medium rounded-md border capitalize ${statusChipClass(
                    s.status
                  )}`}
                >
                  {s.status || "—"}
                </span>
              </div>

              <div>
                <div className="text-sm font-medium text-slate-900 dark:text-slate-100">
                  {s.city || s.name || "—"}
                </div>
                <div className="text-xs text-slate-500 dark:text-slate-400">
                  {s.state || "—"} ·{" "}
                  <span className="font-mono">{formatCoords(s.latitude, s.longitude)}</span>
                </div>
              </div>

              <div className="flex items-center justify-between pt-1">
                <div className="inline-flex items-center gap-2 text-xs font-mono text-slate-600 dark:text-slate-400">
                  <span
                    className={`inline-block w-2 h-2 rounded-full ${freshness.dotClass}`}
                    role="img"
                    aria-label={freshness.label}
                  />
                  <span>{formatRelativeAge(mins)}</span>
                </div>
                {onSelect && (
                  <button
                    type="button"
                    onClick={() => onSelect(s.id)}
                    className={`text-xs font-medium px-2.5 py-1 rounded-md border ${
                      isSelected
                        ? "bg-[#1d4ed8] text-white border-[#1d4ed8]"
                        : "bg-white text-slate-700 border-slate-200 dark:bg-slate-900 dark:text-slate-200 dark:border-slate-700"
                    }`}
                  >
                    {isSelected ? "Viewing" : "Inspect"}
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </>
  );
}

export default function StationList({
  stations,
  loading,
  error,
  onRetry,
  selectedId,
  onSelect,
}: StationListProps) {
  const [search, setSearch] = useState("");
  const [stateFilter, setStateFilter] = useState("");
  const [sourceFilter, setSourceFilter] = useState<SourceFilter>("all");
  const [simExpanded, setSimExpanded] = useState(false);

  const states = useMemo(
    () => Array.from(new Set(stations.map((s) => s.state).filter(Boolean))).sort(),
    [stations]
  );

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return stations.filter((s) => {
      if (stateFilter && s.state !== stateFilter) return false;
      if (sourceFilter === "live" && s.is_simulated) return false;
      if (sourceFilter === "simulated" && !s.is_simulated) return false;
      if (q) {
        const hay = `${s.id} ${s.name} ${s.city ?? ""} ${s.state}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [stations, search, stateFilter, sourceFilter]);

  const liveStations = useMemo(() => filtered.filter((s) => !s.is_simulated), [filtered]);
  const simStations = useMemo(() => filtered.filter((s) => s.is_simulated), [filtered]);

  if (loading) {
    return (
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md p-4 space-y-3" aria-busy="true" aria-label="Loading stations">
        {[0, 1, 2, 3].map((idx) => (
          <div key={idx} className="flex items-center justify-between py-2 animate-pulse">
            <div className="flex items-center gap-4">
              <div className="h-4 w-16 bg-slate-200 dark:bg-slate-800 rounded" />
              <div className="space-y-1.5">
                <div className="h-4 w-36 bg-slate-200 dark:bg-slate-800 rounded" />
                <div className="h-3 w-48 bg-slate-100 dark:bg-slate-800/60 rounded" />
              </div>
            </div>
            <div className="h-5 w-16 bg-slate-200 dark:bg-slate-800 rounded" />
          </div>
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <div role="alert" className="bg-white dark:bg-slate-900 border border-red-200 dark:border-red-900 rounded-md p-6 text-center space-y-3">
        <p className="text-sm font-medium text-red-700 dark:text-red-400">{error}</p>
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="px-3.5 py-1.5 text-xs font-medium rounded-md bg-[#1d4ed8] text-white hover:bg-blue-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1d4ed8] focus-visible:ring-offset-2"
          >
            Retry
          </button>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Search & Filters */}
      <div className="flex flex-col sm:flex-row gap-3 sm:items-center justify-between">
        <div className="flex flex-col sm:flex-row gap-2 sm:items-center flex-1">
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by station ID, city, or name..."
            aria-label="Search stations by name or ID"
            className="w-full sm:max-w-xs px-3 py-1.5 text-sm rounded-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-900 dark:text-slate-100 placeholder:text-slate-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1d4ed8] focus-visible:ring-offset-2"
          />
          <select
            value={stateFilter}
            onChange={(e) => setStateFilter(e.target.value)}
            aria-label="Filter by state"
            className="px-3 py-1.5 text-sm rounded-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1d4ed8] focus-visible:ring-offset-2"
          >
            <option value="">All states</option>
            {states.map((st) => (
              <option key={st} value={st}>
                {st}
              </option>
            ))}
          </select>
        </div>

        <div className="inline-flex rounded-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 p-0.5" role="group" aria-label="Filter by source">
          {(["all", "live", "simulated"] as const).map((src) => (
            <button
              key={src}
              type="button"
              onClick={() => setSourceFilter(src)}
              className={`px-3 py-1 text-xs font-medium rounded-md capitalize transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1d4ed8] ${
                sourceFilter === src
                  ? "bg-[#1d4ed8] text-white"
                  : "text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white"
              }`}
            >
              {src}
            </button>
          ))}
        </div>
      </div>

      {filtered.length === 0 ? (
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md p-8 text-center">
          <p className="text-sm text-slate-600 dark:text-slate-400">
            No stations match the current search or filter criteria.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {/* Group 1: Live hardware */}
          {sourceFilter !== "simulated" && (
            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md overflow-hidden">
              <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between bg-slate-50/70 dark:bg-slate-900">
                <div className="flex items-center gap-2">
                  <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                    Live hardware
                  </h3>
                  <span className="font-mono text-xs text-slate-500 dark:text-slate-400">
                    ({liveStations.length})
                  </span>
                </div>
                <span className="text-xs text-slate-500 dark:text-slate-400">
                  Physical ESP32 nodes
                </span>
              </div>

              {liveStations.length === 0 ? (
                <div className="p-6 text-sm text-slate-500 dark:text-slate-400">
                  No live ESP32 hardware stations connected yet.
                </div>
              ) : (
                <StationTableGroup
                  stations={liveStations}
                  selectedId={selectedId}
                  onSelect={onSelect}
                />
              )}
            </div>
          )}

          {/* Group 2: Simulated (collapsible, collapsed by default) */}
          {sourceFilter !== "live" && simStations.length > 0 && (
            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md overflow-hidden">
              <button
                type="button"
                onClick={() => setSimExpanded((v) => !v)}
                aria-expanded={simExpanded}
                className="w-full px-4 py-3 flex items-center justify-between text-left bg-slate-50/70 dark:bg-slate-900 hover:bg-slate-100/70 dark:hover:bg-slate-800/60 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-[#1d4ed8]"
              >
                <div className="flex items-center gap-2">
                  <span className="text-sm font-semibold text-slate-700 dark:text-slate-300">
                    Simulated
                  </span>
                  <span className="font-mono text-xs text-slate-500 dark:text-slate-400">
                    ({simStations.length})
                  </span>
                  <span className="inline-flex items-center px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide rounded-md border bg-slate-100 text-slate-600 border-slate-200 dark:bg-slate-800 dark:text-slate-400 dark:border-slate-700">
                    SIM
                  </span>
                </div>
                <span className="text-xs font-medium text-[#1d4ed8] dark:text-blue-400">
                  {simExpanded ? "Hide" : "Show"}
                </span>
              </button>

              {simExpanded && (
                <div className="border-t border-slate-200 dark:border-slate-800">
                  <StationTableGroup
                    stations={simStations}
                    selectedId={selectedId}
                    onSelect={onSelect}
                  />
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
