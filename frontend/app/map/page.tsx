"use client";
import { useEffect, useState } from "react";
import dynamic from "next/dynamic";
import BulletinShell from "@/components/bulletin/BulletinShell";
import type { MapApiReadingItem, MapEventItem, MapStationItem } from "@/components/map/MapContent";

const MapContent = dynamic(() => import("@/components/map/MapContent"), { ssr: false });
const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const CATEGORIES = ["", "Rainfall", "Thunderstorm", "Flood", "Heatwave", "Fog", "DustStorm", "StrongWind"];

export default function MapPage() {
  const [events, setEvents] = useState<MapEventItem[]>([]);
  const [stations, setStations] = useState<MapStationItem[]>([]);
  const [apiReadings, setApiReadings] = useState<MapApiReadingItem[]>([]);
  const [category, setCategory] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      fetch(`${API_BASE}/api/v1/weather/events?page_size=200`).then((r) => (r.ok ? r.json() : null)),
      fetch(`${API_BASE}/api/v1/stations`).then((r) => (r.ok ? r.json() : null)),
      fetch(`${API_BASE}/api/v1/weather/api-readings`).then((r) => (r.ok ? r.json() : null)),
    ])
      .then(([ev, st, api]) => {
        if (ev?.items) setEvents(ev.items);
        if (st?.stations) setStations(st.stations);
        if (api?.readings) setApiReadings(api.readings);
      })
      .finally(() => setLoading(false));
  }, []);

  const issuedAt = apiReadings[0]?.recorded_at ?? events[0]?.updated_at ?? null;

  return (
    <BulletinShell issuedAt={issuedAt}>
      <div className="space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-semibold text-slate-900 dark:text-white">India Synoptic Map</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              Active weather events, live OpenWeatherMap temperatures, and station nodes.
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

        {loading && <p className="text-xs text-slate-500">Loading map layers...</p>}

        <MapContent
          events={events}
          stations={stations}
          apiReadings={apiReadings}
          selectedCategory={category}
          heightClass="h-[520px] lg:h-[640px]"
        />
      </div>
    </BulletinShell>
  );
}
