"use client";
import { useEffect, useState } from "react";
import dynamic from "next/dynamic";
import BulletinShell from "@/components/bulletin/BulletinShell";
import type { MapApiReadingItem, MapEventItem, MapStationItem } from "@/components/map/MapContent";
import { formatDateBulletin } from "@/lib/bulletin";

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

  const issuedAt = events[0]?.updated_at ?? null;

  return (
    <BulletinShell issuedAt={issuedAt}>
      <div className="section-rule mb-3 flex flex-col lg:flex-row lg:items-end justify-between gap-2">
        <div>
          <span className="font-label text-[var(--ink-2)] block">Synoptic Analysis</span>
          <h1 className="text-2xl font-semibold">India Synoptic Chart</h1>
        </div>
        <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1 font-label">
          {CATEGORIES.map((cat, idx) => (
            <span key={cat || "all"} className="inline-flex items-center">
              {idx > 0 && <span className="mr-2.5 text-[var(--rule-muted)]">/</span>}
              <button
                type="button"
                onClick={() => setCategory(cat)}
                className={`bg-transparent border-0 p-0 cursor-pointer font-label ${
                  category === cat ? "underline decoration-2 font-bold" : "text-[var(--ink-2)]"
                }`}
              >
                {cat || "All"}
              </button>
            </span>
          ))}
        </div>
      </div>

      {loading && <p className="font-label text-[var(--ink-2)] mb-2">Updating...</p>}

      <MapContent
        events={events}
        stations={stations}
        apiReadings={apiReadings}
        selectedCategory={category}
        heightClass="h-[520px] lg:h-[640px]"
      />
      <p className="mt-2 text-sm text-[var(--ink-2)]">
        <span className="font-label text-[var(--ink)] mr-1.5">Fig. 1</span>
        Active events, {formatDateBulletin(issuedAt)}, simulated stations hollow<sup>2</sup>.
        Symbols: ○ Watch, △ Warning, ■ Critical, ● Real station, ○S Simulated station.
      </p>
    </BulletinShell>
  );
}
