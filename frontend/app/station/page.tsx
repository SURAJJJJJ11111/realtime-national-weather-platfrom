"use client";
import { useCallback, useEffect, useState } from "react";
import BulletinShell from "@/components/bulletin/BulletinShell";
import HistoricalComparisonPanel from "@/components/charts/HistoricalComparisonPanel";
import RiskPredictionCard from "@/components/charts/RiskPredictionCard";
import TufteSmallMultiples, { SeriesPoint } from "@/components/charts/TufteSmallMultiples";
import AutoRefreshBadge from "@/components/ui/AutoRefreshBadge";
import { formatAge, formatTimeIST } from "@/lib/bulletin";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

interface StationRow {
  id: string;
  name: string;
  state: string;
  city?: string | null;
  latitude: number;
  longitude: number;
  status: string;
  is_simulated: boolean;
  last_seen?: string | null;
}

interface StationReadingPoint {
  temperature: number | null;
  humidity: number | null;
  pressure: number | null;
  rain: boolean | null;
  recorded_at: string;
}

interface StationDetail {
  id: string;
  name: string;
  state?: string;
  city?: string | null;
  is_simulated: boolean;
  latest_reading?: StationReadingPoint | null;
  readings?: StationReadingPoint[];
}

export default function StationPage() {
  const [stations, setStations] = useState<StationRow[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [detail, setDetail] = useState<StationDetail | null>(null);
  const [windowMode, setWindowMode] = useState<"24h" | "7d">("24h");
  const [loading, setLoading] = useState(true);

  const loadStations = useCallback(() => {
    fetch(`${API_BASE}/api/v1/stations`)
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        const list: StationRow[] = data?.stations ?? [];
        setStations(list);
        setSelectedId((prev) => {
          if (prev) return prev;
          const hw = list.find((s) => !s.is_simulated);
          return hw ? hw.id : list[0]?.id ?? "";
        });
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    loadStations();
  }, [loadStations]);

  const fetchDetail = useCallback(() => {
    if (!selectedId) return;
    fetch(`${API_BASE}/api/v1/stations/${selectedId}?window=${windowMode}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (data) setDetail(data);
      });
  }, [selectedId, windowMode]);

  useEffect(() => {
    fetchDetail();
  }, [fetchDetail]);

  const seriesSource =
    detail?.readings && detail.readings.length > 0
      ? detail.readings
      : detail?.latest_reading
      ? [detail.latest_reading]
      : [];
  const latest = detail?.latest_reading;

  const tempSeries: SeriesPoint[] = seriesSource
    .filter((r): r is StationReadingPoint & { temperature: number } => r.temperature != null)
    .map((r) => ({ label: formatTimeIST(r.recorded_at), value: r.temperature }));
  const humSeries: SeriesPoint[] = seriesSource
    .filter((r): r is StationReadingPoint & { humidity: number } => r.humidity != null)
    .map((r) => ({ label: formatTimeIST(r.recorded_at), value: r.humidity }));
  const presSeries: SeriesPoint[] = seriesSource
    .filter((r): r is StationReadingPoint & { pressure: number } => r.pressure != null)
    .map((r) => ({ label: formatTimeIST(r.recorded_at), value: r.pressure }));

  const hardwareCount = stations.filter((s) => !s.is_simulated).length;
  const simulatedCount = stations.filter((s) => s.is_simulated).length;

  return (
    <BulletinShell issuedAt={latest?.recorded_at}>
      <div className="space-y-6">
        {/* Clean Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-semibold text-slate-900 dark:text-white">
              Stations &amp; Time-Series
            </h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              Physical hardware telemetry separated from simulated test nodes, plus 2015–2024 historical climatology.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <AutoRefreshBadge intervalSeconds={30} onRefresh={fetchDetail} />
            <span className="px-2.5 py-1 text-xs font-mono rounded-md border border-blue-200 bg-blue-50 text-[#1d4ed8] dark:border-blue-800 dark:bg-blue-950/50 dark:text-blue-300">
              {hardwareCount} Hardware
            </span>
            <span className="px-2.5 py-1 text-xs font-mono rounded-md border border-slate-200 bg-slate-100 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">
              {simulatedCount} Simulated [S]
            </span>
          </div>
        </div>

        {/* Clean Stations Table */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md overflow-hidden">
          {loading ? (
            <div className="p-6 space-y-2 animate-pulse">
              {[0, 1, 2].map((i) => (
                <div key={i} className="h-9 bg-slate-100 dark:bg-slate-800 rounded" />
              ))}
            </div>
          ) : stations.length === 0 ? (
            <p className="p-6 text-sm text-slate-500 dark:text-slate-400">No observation stations registered.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-slate-800 text-xs font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    <th scope="col" className="py-3 px-4">Station ID</th>
                    <th scope="col" className="py-3 px-4">Name</th>
                    <th scope="col" className="py-3 px-4">Location</th>
                    <th scope="col" className="py-3 px-4">Source Type</th>
                    <th scope="col" className="py-3 px-4">Last Seen</th>
                    <th scope="col" className="py-3 px-4">Status</th>
                    <th scope="col" className="py-3 px-4 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {stations.map((s) => {
                    const isSelected = selectedId === s.id;
                    return (
                      <tr
                        key={s.id}
                        className={
                          isSelected
                            ? "bg-blue-50/60 dark:bg-blue-950/30"
                            : "hover:bg-slate-50 dark:hover:bg-slate-800/50"
                        }
                      >
                        <td className="py-3 px-4 font-mono text-xs font-semibold text-slate-900 dark:text-white">
                          {s.id}
                        </td>
                        <td className="py-3 px-4 text-sm font-medium text-slate-900 dark:text-slate-100">
                          {s.name}
                        </td>
                        <td className="py-3 px-4 text-sm text-slate-600 dark:text-slate-400">
                          {s.city ? `${s.city}, ` : ""}{s.state}
                        </td>
                        <td className="py-3 px-4">
                          <span
                            className={`inline-flex px-2 py-0.5 text-[11px] font-mono rounded border ${
                              s.is_simulated
                                ? "bg-slate-100 text-slate-600 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700"
                                : "bg-blue-50 text-[#1d4ed8] border-blue-200 dark:bg-blue-950/60 dark:text-blue-300 dark:border-blue-800"
                            }`}
                          >
                            {s.is_simulated ? "Simulated [S]" : "Real Hardware"}
                          </span>
                        </td>
                        <td className="py-3 px-4 font-mono text-xs text-slate-500 dark:text-slate-400">
                          {formatAge(s.last_seen)}
                        </td>
                        <td className="py-3 px-4 text-xs uppercase font-mono text-emerald-700 dark:text-emerald-400">
                          {s.status}
                        </td>
                        <td className="py-3 px-4 text-right">
                          <button
                            type="button"
                            onClick={() => setSelectedId(s.id)}
                            className={`px-2.5 py-1 text-xs font-medium rounded border transition-colors ${
                              isSelected
                                ? "border-[#1d4ed8] bg-[#1d4ed8] text-white"
                                : "border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800"
                            }`}
                          >
                            {isSelected ? "Viewing" : "Inspect"}
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Selected Station Time-Series Card */}
        <section
          aria-label="Station meteorological small multiples"
          className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md p-4 sm:p-6 space-y-4"
        >
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-slate-200 dark:border-slate-800">
            <div>
              <div className="flex items-center gap-2">
                <span className="text-xs font-mono uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  {windowMode.toUpperCase()} Observation Trace · {detail?.id ?? "—"}
                </span>
                {detail && (
                  <span
                    className={`px-1.5 py-0.5 text-[10px] font-mono rounded ${
                      detail.is_simulated
                        ? "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"
                        : "bg-blue-50 text-[#1d4ed8] dark:bg-blue-950/60 dark:text-blue-300"
                    }`}
                  >
                    {detail.is_simulated ? "SIMULATED" : "HARDWARE IOT"}
                  </span>
                )}
              </div>
              <h2 className="text-lg font-semibold text-slate-900 dark:text-white mt-0.5">
                {detail?.name ?? "Select a station"}
              </h2>
            </div>

            <div className="flex items-center gap-3">
              {latest && (
                <span className="font-mono text-xs text-slate-500 dark:text-slate-400">
                  Latest: {formatTimeIST(latest.recorded_at)} IST
                </span>
              )}
              <div className="inline-flex rounded border border-slate-200 dark:border-slate-700 p-0.5 bg-slate-50 dark:bg-slate-800">
                {(["24h", "7d"] as const).map((w) => (
                  <button
                    key={w}
                    type="button"
                    onClick={() => setWindowMode(w)}
                    className={`px-2.5 py-1 text-xs font-medium rounded ${
                      windowMode === w ? "bg-[#1d4ed8] text-white" : "text-slate-600 dark:text-slate-300"
                    }`}
                  >
                    {w}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {/* Quick Live KPIs */}
          <div className="grid grid-cols-3 gap-3">
            <div className="p-3 rounded border border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-800/40">
              <div className="text-[11px] uppercase tracking-wider text-slate-500 dark:text-slate-400">Temperature</div>
              <div className="text-lg font-semibold font-mono text-[#1d4ed8] dark:text-blue-400">
                {latest?.temperature != null ? `${latest.temperature.toFixed(1)} °C` : "—"}
              </div>
            </div>
            <div className="p-3 rounded border border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-800/40">
              <div className="text-[11px] uppercase tracking-wider text-slate-500 dark:text-slate-400">Humidity</div>
              <div className="text-lg font-semibold font-mono text-slate-900 dark:text-white">
                {latest?.humidity != null ? `${latest.humidity.toFixed(1)} %` : "—"}
              </div>
            </div>
            <div className="p-3 rounded border border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-800/40">
              <div className="text-[11px] uppercase tracking-wider text-slate-500 dark:text-slate-400">Pressure</div>
              <div className="text-lg font-semibold font-mono text-slate-900 dark:text-white">
                {latest?.pressure != null ? `${latest.pressure.toFixed(1)} hPa` : "—"}
              </div>
            </div>
          </div>

          <TufteSmallMultiples
            temperature={tempSeries}
            humidity={humSeries}
            pressure={presSeries}
            xStartLabel={windowMode === "24h" ? "-24h" : "-7d"}
            xEndLabel="Now"
          />
        </section>

        <RiskPredictionCard
          initialTemp={latest?.temperature}
          initialHumidity={latest?.humidity}
          initialPressure={latest?.pressure}
          stationName={detail?.name}
        />

        <HistoricalComparisonPanel />
      </div>
    </BulletinShell>
  );
}
