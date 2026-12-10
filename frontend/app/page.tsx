"use client";
import { useCallback, useEffect, useState } from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import BulletinShell from "@/components/bulletin/BulletinShell";
import StationList, { StationItem } from "@/components/stations/StationList";
import MapToolbar from "@/components/map/MapToolbar";
import AutoRefreshBadge from "@/components/ui/AutoRefreshBadge";
import type {
  MapApiReadingItem,
  MapEventItem,
  MapLayerType,
} from "@/components/map/MapContent";
import { formatAge, formatTimeIST, severityWord } from "@/lib/bulletin";

const MapContent = dynamic(() => import("@/components/map/MapContent"), { ssr: false });
const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export default function HomePage() {
  const [events, setEvents] = useState<MapEventItem[]>([]);
  const [stations, setStations] = useState<StationItem[]>([]);
  const [apiReadings, setApiReadings] = useState<MapApiReadingItem[]>([]);
  const [selectedState, setSelectedState] = useState<string>("");
  const [selectedCity, setSelectedCity] = useState<string>("");
  const [activeLayer, setActiveLayer] = useState<MapLayerType>("temperature");
  const [showHeatmap, setShowHeatmap] = useState<boolean>(true);
  const [lastUpdatedAt, setLastUpdatedAt] = useState<string | null>(null);
  const [catalogTotal, setCatalogTotal] = useState<number>(0);
  const [loading, setLoading] = useState(true);
  const [refreshingLive, setRefreshingLive] = useState(false);
  const [stationError, setStationError] = useState<string | null>(null);
  const [issuedAt, setIssuedAt] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setStationError(null);
    try {
      const [evRes, stRes, apiRes] = await Promise.all([
        fetch(`${API_BASE}/api/v1/weather/events?page_size=100`).then((r) => (r.ok ? r.json() : null)),
        fetch(`${API_BASE}/api/v1/stations`).then((r) => {
          if (!r.ok) throw new Error(`Stations API returned ${r.status}`);
          return r.json();
        }),
        fetch(`${API_BASE}/api/v1/weather/api-readings`).then((r) => (r.ok ? r.json() : null)),
      ]);
      const evList: MapEventItem[] = evRes?.items ?? [];
      const stList: StationItem[] = stRes?.stations ?? [];
      const apiList: MapApiReadingItem[] = apiRes?.readings ?? [];
      setEvents(evList);
      setStations(stList);
      setApiReadings(apiList);
      setLastUpdatedAt(apiRes?.last_updated_at ?? apiList[0]?.recorded_at ?? null);
      setCatalogTotal(apiRes?.catalog_total ?? apiList.length);

      const latestIso =
        apiList[0]?.recorded_at ??
        evList[0]?.updated_at ??
        stList.find((s) => s.last_seen)?.last_seen ??
        new Date().toISOString();
      setIssuedAt(latestIso);
    } catch {
      setStationError("Unable to load weather station telemetry. Verify the backend service is running.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  async function handleRefreshLive() {
    setRefreshingLive(true);
    try {
      const qs = selectedState ? `?state=${encodeURIComponent(selectedState)}` : "";
      await fetch(`${API_BASE}/api/v1/weather/refresh-live${qs}`, { method: "POST" });
      await loadAll();
    } finally {
      setRefreshingLive(false);
    }
  }

  const allStates = Array.from(
    new Set([
      ...apiReadings.map((r) => r.state).filter((s): s is string => Boolean(s)),
      ...stations.map((s) => s.state).filter(Boolean),
      ...events.map((e) => e.state).filter(Boolean),
    ])
  ).sort();

  const allDistricts = Array.from(
    new Set([
      ...apiReadings
        .filter((r) => !selectedState || (r.state ?? "").toLowerCase() === selectedState.toLowerCase())
        .map((r) => r.city)
        .filter((c): c is string => Boolean(c)),
      ...stations
        .filter((s) => !selectedState || s.state.toLowerCase() === selectedState.toLowerCase())
        .map((s) => s.city)
        .filter((c): c is string => Boolean(c)),
    ])
  ).sort();

  const matchLoc = (st?: string | null, ct?: string | null) => {
    if (selectedState && (st ?? "").toLowerCase() !== selectedState.toLowerCase()) return false;
    if (selectedCity && (ct ?? "").toLowerCase() !== selectedCity.toLowerCase()) return false;
    return true;
  };

  const filteredEvents = events.filter((e) => matchLoc(e.state, e.city));
  const filteredStations = stations.filter((s) => matchLoc(s.state, s.city));
  const filteredApiReadings = apiReadings.filter((r) => matchLoc(r.state, r.city));

  return (
    <BulletinShell issuedAt={issuedAt}>
      {/* Top 12-column overview: Map + Active Events Summary */}
      <section aria-label="Synoptic map and active events" className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-8 space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h1 className="text-lg font-semibold text-slate-900 dark:text-white">
              National Weather Overview
            </h1>
            <div className="flex flex-wrap items-center gap-3 text-xs text-slate-500 dark:text-slate-400">
              <span className="inline-flex items-center gap-1">
                <span className="w-2.5 h-2.5 rounded-full bg-[#1d4ed8] inline-block" /> Hardware IoT
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="w-2.5 h-2.5 rounded-full border border-slate-500 bg-white inline-block" /> Simulated [S]
              </span>
              <span className="font-mono text-[#1d4ed8] dark:text-blue-400">27° OWM Live API</span>
              <AutoRefreshBadge intervalSeconds={60} onRefresh={loadAll} />
              <button
                type="button"
                onClick={handleRefreshLive}
                disabled={refreshingLive}
                className="px-2.5 py-1 text-xs font-medium rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-700 disabled:opacity-50"
              >
                {refreshingLive ? "Refreshing..." : "Refresh Live"}
              </button>
            </div>
          </div>

          <MapToolbar
            states={allStates}
            districts={allDistricts}
            selectedState={selectedState}
            selectedCity={selectedCity}
            activeLayer={activeLayer}
            showHeatmap={showHeatmap}
            lastUpdatedAt={lastUpdatedAt}
            districtCoverage={{ live: apiReadings.length, total: catalogTotal || apiReadings.length }}
            onStateChange={setSelectedState}
            onCityChange={setSelectedCity}
            onLayerChange={setActiveLayer}
            onToggleHeatmap={() => setShowHeatmap((v) => !v)}
            onReset={() => {
              setSelectedState("");
              setSelectedCity("");
            }}
          />

          <MapContent
            events={events}
            stations={stations}
            apiReadings={apiReadings}
            selectedState={selectedState}
            selectedCity={selectedCity}
            activeLayer={activeLayer}
            showHeatmap={showHeatmap}
            onStateChange={(st) => {
              setSelectedState(st);
              setSelectedCity("");
            }}
          />
        </div>

        <aside className="lg:col-span-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md overflow-hidden flex flex-col">
          <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">Active Events</h2>
            <Link href="/events" className="text-xs font-medium text-[#1d4ed8] dark:text-blue-400 hover:underline">
              View all
            </Link>
          </div>

          {loading ? (
            <div className="p-4 space-y-3 animate-pulse">
              {[0, 1, 2].map((i) => (
                <div key={i} className="h-12 bg-slate-100 dark:bg-slate-800 rounded" />
              ))}
            </div>
          ) : filteredEvents.length === 0 ? (
            <p className="p-4 text-sm text-slate-500 dark:text-slate-400">
              No active weather events reported{selectedState ? ` in ${selectedState}` : ""}.
            </p>
          ) : (
            <ul className="divide-y divide-slate-200 dark:divide-slate-800">
              {filteredEvents.slice(0, 8).map((ev) => {
                const level = severityWord(ev.severity);
                const levelCls =
                  level === "Critical"
                    ? "text-red-700 bg-red-50 border-red-200 dark:text-red-300 dark:bg-red-950/50 dark:border-red-800"
                    : level === "Warning"
                    ? "text-amber-700 bg-amber-50 border-amber-200 dark:text-amber-300 dark:bg-amber-950/50 dark:border-amber-800"
                    : "text-[#1d4ed8] bg-blue-50 border-blue-200 dark:text-blue-300 dark:bg-blue-950/50 dark:border-blue-800";
                return (
                  <li key={ev.id} className="p-4 hover:bg-slate-50 dark:hover:bg-slate-800/50 transition-colors">
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <span className={`inline-flex px-2 py-0.5 text-[11px] font-medium rounded-md border ${levelCls}`}>
                        {level} · {ev.category}
                      </span>
                      <span className="font-mono text-xs text-slate-500 dark:text-slate-400">
                        {formatTimeIST(ev.updated_at)} IST
                      </span>
                    </div>
                    <Link
                      href={`/events/${ev.id}`}
                      className="text-sm font-medium text-slate-900 dark:text-slate-100 hover:text-[#1d4ed8] dark:hover:text-blue-400 hover:underline block"
                    >
                      {ev.title}
                    </Link>
                    <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                      {ev.city ? `${ev.city}, ` : ""}{ev.state} · {ev.source_count ?? 1} source(s)
                    </p>
                  </li>
                );
              })}
            </ul>
          )}
        </aside>
      </section>

      {/* Stations Section (Redesigned) */}
      <section aria-label="Observation stations" className="mt-8 space-y-3">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
              Observation Stations
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Physical ESP32 hardware is separated from simulated test nodes.
            </p>
          </div>
          <Link href="/station" className="text-xs font-medium text-[#1d4ed8] dark:text-blue-400 hover:underline">
            Station telemetry
          </Link>
        </div>

        <StationList
          stations={filteredStations}
          loading={loading}
          error={stationError}
          onRetry={loadAll}
        />
      </section>

      {/* Live OpenWeatherMap API Observations */}
      <section aria-label="Live OpenWeatherMap observations" className="mt-8 space-y-3">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
              OpenWeatherMap Live Feed
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Latest non-simulated reference readings ingested via weather.api.
            </p>
          </div>
          <span className="font-mono text-xs text-slate-500 dark:text-slate-400">
            {filteredApiReadings.length} cities
          </span>
        </div>

        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md overflow-hidden">
          {filteredApiReadings.length === 0 ? (
            <p className="p-6 text-sm text-slate-500 dark:text-slate-400">
              No live OpenWeatherMap API readings recorded{selectedState ? ` for ${selectedState}` : " yet"}.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-slate-800 text-xs font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    <th scope="col" className="py-3 px-4">City</th>
                    <th scope="col" className="py-3 px-4">Temp</th>
                    <th scope="col" className="py-3 px-4">Humidity</th>
                    <th scope="col" className="py-3 px-4">Pressure</th>
                    <th scope="col" className="py-3 px-4">Wind</th>
                    <th scope="col" className="py-3 px-4">Condition</th>
                    <th scope="col" className="py-3 px-4">Updated</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {filteredApiReadings.map((r) => (
                    <tr key={r.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/50">
                      <td className="py-3 px-4">
                        <div className="text-sm font-medium text-slate-900 dark:text-slate-100">
                          {r.city ?? "—"}
                        </div>
                        <div className="text-xs text-slate-500 dark:text-slate-400">
                          {r.state ?? "—"}
                        </div>
                      </td>
                      <td className="py-3 px-4 font-mono text-sm font-semibold text-[#1d4ed8] dark:text-blue-400">
                        {r.temperature !== null ? `${r.temperature.toFixed(1)} °C` : "—"}
                      </td>
                      <td className="py-3 px-4 font-mono text-sm text-slate-700 dark:text-slate-300">
                        {r.humidity !== null ? `${r.humidity}%` : "—"}
                      </td>
                      <td className="py-3 px-4 font-mono text-sm text-slate-700 dark:text-slate-300">
                        {r.pressure !== null ? `${r.pressure} hPa` : "—"}
                      </td>
                      <td className="py-3 px-4 font-mono text-sm text-slate-700 dark:text-slate-300">
                        {r.wind_speed !== null ? `${r.wind_speed.toFixed(1)} km/h` : "—"}
                      </td>
                      <td className="py-3 px-4 text-sm text-slate-700 dark:text-slate-300">
                        {r.weather_condition ?? "—"}
                      </td>
                      <td className="py-3 px-4 font-mono text-xs text-slate-500 dark:text-slate-400">
                        {formatAge(r.recorded_at)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </section>
    </BulletinShell>
  );
}
