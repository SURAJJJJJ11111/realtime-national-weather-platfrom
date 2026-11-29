"use client";
import { useEffect, useState } from "react";
import BulletinShell from "@/components/bulletin/BulletinShell";
import TufteSmallMultiples, { SeriesPoint } from "@/components/charts/TufteSmallMultiples";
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

interface StationDetail {
  id: string;
  name: string;
  latest_reading?: {
    temperature: number | null;
    humidity: number | null;
    pressure: number | null;
    rain: boolean | null;
    recorded_at: string;
  } | null;
}

export default function StationPage() {
  const [stations, setStations] = useState<StationRow[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [detail, setDetail] = useState<StationDetail | null>(null);
  const [windowMode, setWindowMode] = useState<"24h" | "7d">("24h");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch(`${API_BASE}/api/v1/stations`)
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        const list: StationRow[] = data?.stations ?? [];
        setStations(list);
        if (list.length > 0) setSelectedId(list[0].id);
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    fetch(`${API_BASE}/api/v1/stations/${selectedId}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (data) setDetail(data);
      });
  }, [selectedId]);

  const latest = detail?.latest_reading;
  const tempSeries: SeriesPoint[] =
    latest?.temperature != null
      ? [{ label: formatTimeIST(latest.recorded_at), value: latest.temperature }]
      : [];
  const humSeries: SeriesPoint[] =
    latest?.humidity != null
      ? [{ label: formatTimeIST(latest.recorded_at), value: latest.humidity }]
      : [];
  const presSeries: SeriesPoint[] =
    latest?.pressure != null
      ? [{ label: formatTimeIST(latest.recorded_at), value: latest.pressure }]
      : [];

  return (
    <BulletinShell issuedAt={latest?.recorded_at}>
      <div className="section-rule mb-4 flex flex-col sm:flex-row sm:items-end justify-between gap-3">
        <div>
          <span className="font-label text-[var(--ink-2)] block">Observation Network</span>
          <h1 className="text-2xl font-semibold">Stations &amp; Time-Series</h1>
        </div>
        <div className="flex items-center gap-3 font-label">
          {(["24h", "7d"] as const).map((w, i) => (
            <span key={w}>
              {i > 0 && <span className="mr-3 text-[var(--rule-muted)]">/</span>}
              <button
                type="button"
                onClick={() => setWindowMode(w)}
                className={`bg-transparent border-0 p-0 cursor-pointer font-label ${
                  windowMode === w ? "underline decoration-2 font-bold" : "text-[var(--ink-2)]"
                }`}
              >
                {w}
              </button>
            </span>
          ))}
        </div>
      </div>

      {loading && <p className="font-label text-[var(--ink-2)] mb-2">Updating...</p>}

      {/* Current Readings Table */}
      <table className="bulletin-table mb-8">
        <thead>
          <tr>
            <th>Station</th>
            <th>Name</th>
            <th>State</th>
            <th>Type<sup>2</sup></th>
            <th>Age</th>
            <th>Status</th>
            <th>Select</th>
          </tr>
        </thead>
        <tbody>
          {stations.map((s) => (
            <tr key={s.id}>
              <td className="font-mono-tabular font-semibold">{s.id}</td>
              <td>{s.name}</td>
              <td>{s.city ? `${s.city}, ` : ""}{s.state}</td>
              <td className="font-label">{s.is_simulated ? "Simulated [S]" : "Real"}</td>
              <td className="font-mono-tabular text-sm">{formatAge(s.last_seen)}</td>
              <td className="font-label">{s.status}</td>
              <td>
                <button
                  type="button"
                  onClick={() => setSelectedId(s.id)}
                  className={`bg-transparent border-0 p-0 cursor-pointer font-label underline ${
                    selectedId === s.id ? "font-bold" : "text-[var(--ink-2)]"
                  }`}
                >
                  {selectedId === s.id ? "Viewing" : "Inspect"}
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      {/* Tufte Small Multiples */}
      <section aria-label="Station meteorological small multiples">
        <div className="section-rule mb-3 flex items-baseline justify-between">
          <div>
            <span className="font-label text-[var(--ink-2)] block">
              {windowMode.toUpperCase()} Observation Trace — {detail?.id ?? "None"}
            </span>
            <h2 className="text-xl font-semibold">
              {detail?.name ?? "Select a station"}
            </h2>
          </div>
          {latest && (
            <span className="font-mono-tabular text-xs text-[var(--ink-2)]">
              Latest: {formatTimeIST(latest.recorded_at)} IST
            </span>
          )}
        </div>

        <TufteSmallMultiples
          temperature={tempSeries}
          humidity={humSeries}
          pressure={presSeries}
          xStartLabel={windowMode === "24h" ? "-24h" : "-7d"}
          xEndLabel="Now"
        />
      </section>
    </BulletinShell>
  );
}
