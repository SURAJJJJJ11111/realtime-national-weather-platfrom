"use client";
import { useEffect, useState } from "react";
import dynamic from "next/dynamic";
import BulletinShell from "@/components/bulletin/BulletinShell";
import MapToolbar from "@/components/map/MapToolbar";
import type {
  MapApiReadingItem,
  MapEventItem,
  MapLayerType,
  MapStationItem,
} from "@/components/map/MapContent";

const MapContent = dynamic(() => import("@/components/map/MapContent"), { ssr: false });
const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const CATEGORIES = ["", "Rainfall", "Thunderstorm", "Flood", "Heatwave", "Fog", "DustStorm", "StrongWind"];

export default function MapPage() {
  const [events, setEvents] = useState<MapEventItem[]>([]);
  const [stations, setStations] = useState<MapStationItem[]>([]);
  const [apiReadings, setApiReadings] = useState<MapApiReadingItem[]>([]);
  const [category, setCategory] = useState("");
  const [selectedState, setSelectedState] = useState("");
  const [selectedCity, setSelectedCity] = useState("");
  const [activeLayer, setActiveLayer] = useState<MapLayerType>("temperature");
  const [showHeatmap, setShowHeatmap] = useState<boolean>(true);
  const [lastUpdatedAt, setLastUpdatedAt] = useState<string | null>(null);
  const [catalogTotal, setCatalogTotal] = useState<number>(0);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (typeof window !== "undefined") {
      const qs = new URLSearchParams(window.location.search);
      const st = qs.get("state");
      const dist = qs.get("district") ?? qs.get("city");
      if (st) setSelectedState(st);
      if (dist) setSelectedCity(dist);
    }
    Promise.all([
      fetch(`${API_BASE}/api/v1/weather/events?page_size=200`).then((r) => (r.ok ? r.json() : null)),
      fetch(`${API_BASE}/api/v1/stations`).then((r) => (r.ok ? r.json() : null)),
      fetch(`${API_BASE}/api/v1/weather/api-readings`).then((r) => (r.ok ? r.json() : null)),
    ])
      .then(([ev, st, api]) => {
        if (ev?.items) setEvents(ev.items);
        if (st?.stations) setStations(st.stations);
        if (api?.readings) {
          setApiReadings(api.readings);
          setLastUpdatedAt(api.last_updated_at ?? api.readings[0]?.recorded_at ?? null);
          setCatalogTotal(api.catalog_total ?? api.readings.length);
        }
      })
      .finally(() => setLoading(false));
  }, []);

  const issuedAt = lastUpdatedAt ?? events[0]?.updated_at ?? null;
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

  return (
    <BulletinShell issuedAt={issuedAt}>
      <div className="space-y-3">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-semibold text-slate-900 dark:text-white">India Synoptic Map</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              All 28 states &amp; 8 UTs · District-level live OpenWeatherMap, hardware IoT, and simulated nodes.
            </p>
          </div>
          <div className="flex flex-wrap gap-1 rounded-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 p-0.5">
            {CATEGORIES.map((cat) => (
              <button
                key={cat || "all"}
                type="button"
                onClick={() => setCategory(cat)}
                className={`px-2.5 py-1 text-xs font-medium rounded-md transition-colors ${
                  category === cat ? "bg-[#1d4ed8] text-white" : "text-slate-600 dark:text-slate-300"
                }`}
              >
                {cat || "All"}
              </button>
            ))}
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

        {loading && <p className="text-xs text-slate-500">Loading map layers...</p>}

        <MapContent
          events={events}
          stations={stations}
          apiReadings={apiReadings}
          selectedCategory={category}
          selectedState={selectedState}
          selectedCity={selectedCity}
          activeLayer={activeLayer}
          showHeatmap={showHeatmap}
          onStateChange={(st) => {
            setSelectedState(st);
            setSelectedCity("");
          }}
          heightClass="h-[540px] lg:h-[660px]"
        />
      </div>
    </BulletinShell>
  );
}
