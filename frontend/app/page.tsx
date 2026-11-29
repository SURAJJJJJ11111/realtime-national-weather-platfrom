"use client";
import { useEffect, useState } from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import BulletinShell from "@/components/bulletin/BulletinShell";
import type {
  MapApiReadingItem,
  MapEventItem,
  MapStationItem,
} from "@/components/map/MapContent";
import {
  formatAge,
  formatDateBulletin,
  formatTimeIST,
  severityClass,
  severityWord,
} from "@/lib/bulletin";

const MapContent = dynamic(() => import("@/components/map/MapContent"), { ssr: false });
const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export default function HomePage() {
  const [events, setEvents] = useState<MapEventItem[]>([]);
  const [stations, setStations] = useState<MapStationItem[]>([]);
  const [apiReadings, setApiReadings] = useState<MapApiReadingItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [issuedAt, setIssuedAt] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const [evRes, stRes, apiRes] = await Promise.all([
          fetch(`${API_BASE}/api/v1/weather/events?page_size=100`).then((r) => (r.ok ? r.json() : null)),
          fetch(`${API_BASE}/api/v1/stations`).then((r) => (r.ok ? r.json() : null)),
          fetch(`${API_BASE}/api/v1/weather/api-readings`).then((r) => (r.ok ? r.json() : null)),
        ]);
        if (!active) return;
        const evList: MapEventItem[] = evRes?.items ?? [];
        const stList: MapStationItem[] = stRes?.stations ?? [];
        const apiList: MapApiReadingItem[] = apiRes?.readings ?? [];
        setEvents(evList);
        setStations(stList);
        setApiReadings(apiList);

        const latestIso =
          apiList[0]?.recorded_at ??
          evList[0]?.updated_at ??
          stList.find((s) => s.last_seen)?.last_seen ??
          new Date().toISOString();
        setIssuedAt(latestIso);
      } catch {
        // Keep previous state on transient network error
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, []);

  const captionDate = formatDateBulletin(issuedAt);
  const nowIST = formatTimeIST(issuedAt);

  return (
    <BulletinShell issuedAt={issuedAt}>
      {loading && (
        <p className="font-label text-[var(--ink-2)] mb-3">Updating...</p>
      )}

      {/* Asymmetric 12-column bulletin grid */}
      <section
        aria-label="Synoptic chart and active event summary"
        className={`grid grid-cols-1 lg:grid-cols-12 gap-6 ${loading ? "opacity-60" : ""}`}
      >
        {/* Left 8 columns: Synoptic Map */}
        <div className="lg:col-span-8">
          <div className="section-rule mb-2 flex items-baseline justify-between">
            <span className="font-label text-[var(--ink-2)]">Synoptic Chart</span>
            <span className="font-mono-tabular text-xs text-[var(--ink-2)]">
              ○ Watch · △ Warning · ■ Critical · ● Real · ○S Simulated · <span className="text-[var(--iso)]">27°</span> OWM
            </span>
          </div>
          <MapContent events={events} stations={stations} apiReadings={apiReadings} />
          <p className="mt-2 text-sm text-[var(--ink-2)]">
            <span className="font-label text-[var(--ink)] mr-1.5">Fig. 1</span>
            Active events &amp; OpenWeatherMap temperatures, {captionDate}, simulated stations hollow<sup>2</sup>.
          </p>
        </div>

        {/* Right 4 columns: Numbered Summary */}
        <aside className="lg:col-span-4">
          <div className="section-rule mb-3 flex items-baseline justify-between">
            <div>
              <span className="font-label text-[var(--ink-2)] block">Section I</span>
              <h2 className="text-xl font-semibold">Summary</h2>
            </div>
            <Link href="/events" className="font-label">
              All Events
            </Link>
          </div>

          {events.length === 0 ? (
            <p className="text-sm text-[var(--ink-2)] py-4 border-t border-[var(--rule-muted)]">
              No active events for this area as of {nowIST}.
            </p>
          ) : (
            <ol className="divide-y divide-[var(--rule-muted)] border-t border-b border-[var(--rule)]">
              {events.slice(0, 10).map((ev, idx) => (
                <li key={ev.id} className="py-2.5">
                  <div className="flex items-baseline gap-2.5">
                    <span className="font-mono-tabular text-xs text-[var(--ink-2)] shrink-0">
                      {String(idx + 1).padStart(2, "0")}
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-baseline justify-between gap-2">
                        <span className={`font-label ${severityClass(ev.severity)}`}>
                          {severityWord(ev.severity)} · {ev.category}
                        </span>
                        <span className="font-mono-tabular text-xs text-[var(--ink-2)]">
                          {formatTimeIST(ev.updated_at)} IST
                        </span>
                      </div>
                      <Link
                        href={`/events/${ev.id}`}
                        className="block font-semibold text-[15px] leading-snug mt-0.5"
                      >
                        {ev.title}
                      </Link>
                      <div className="font-mono-tabular text-xs text-[var(--ink-2)] mt-0.5">
                        {ev.city ? `${ev.city}, ` : ""}{ev.state} · {ev.source_count ?? 1} source(s) · {ev.report_count} report(s)
                      </div>
                    </div>
                  </div>
                </li>
              ))}
            </ol>
          )}
        </aside>
      </section>

      {/* Live OpenWeatherMap API Observations (Real API Data) */}
      <section aria-label="Live OpenWeatherMap observations" className="mt-8">
        <div className="section-rule mb-3 flex items-baseline justify-between">
          <div>
            <span className="font-label text-[var(--ink-2)] block">Section II · Real API</span>
            <h2 className="text-xl font-semibold">Live OpenWeatherMap Observations</h2>
          </div>
          <span className="font-mono-tabular text-xs text-[var(--ink-2)]">
            {apiReadings.length} cities
          </span>
        </div>

        {apiReadings.length === 0 ? (
          <p className="text-sm text-[var(--ink-2)] py-4 border-t border-[var(--rule-muted)]">
            No live API readings recorded as of {nowIST}.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="bulletin-table">
              <thead>
                <tr>
                  <th>City</th>
                  <th>State</th>
                  <th>Temp (°C)</th>
                  <th>Humidity</th>
                  <th>Pressure</th>
                  <th>Wind</th>
                  <th>Condition</th>
                  <th>Age</th>
                </tr>
              </thead>
              <tbody>
                {apiReadings.map((r) => (
                  <tr key={r.id}>
                    <td className="font-semibold">{r.city ?? "—"}</td>
                    <td>{r.state ?? "—"}</td>
                    <td className="font-mono-tabular font-semibold text-[var(--iso)]">
                      {r.temperature != null ? r.temperature.toFixed(1) : "—"}
                    </td>
                    <td className="font-mono-tabular text-sm">
                      {r.humidity != null ? `${r.humidity}%` : "—"}
                    </td>
                    <td className="font-mono-tabular text-sm">
                      {r.pressure != null ? `${r.pressure} hPa` : "—"}
                    </td>
                    <td className="font-mono-tabular text-sm">
                      {r.wind_speed != null ? `${r.wind_speed.toFixed(1)} km/h` : "—"}
                    </td>
                    <td className="text-sm">{r.weather_condition ?? "—"}</td>
                    <td className="font-mono-tabular text-sm">{formatAge(r.recorded_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Stations Ruled Table */}
      <section aria-label="Observation stations" className="mt-8">
        <div className="section-rule mb-3 flex items-baseline justify-between">
          <div>
            <span className="font-label text-[var(--ink-2)] block">Section III · IoT Network</span>
            <h2 className="text-xl font-semibold">Stations</h2>
          </div>
          <Link href="/station" className="font-label">
            Station Time-Series
          </Link>
        </div>

        {stations.length === 0 ? (
          <p className="text-sm text-[var(--ink-2)] py-4 border-t border-[var(--rule-muted)]">
            No observation stations registered as of {nowIST}.
          </p>
        ) : (
          <>
            <div className="hidden md:block overflow-x-auto">
              <table className="bulletin-table">
                <thead>
                  <tr>
                    <th>Station ID</th>
                    <th>Location</th>
                    <th>Coordinates<sup>1</sup></th>
                    <th>Type<sup>2</sup></th>
                    <th>Age of Last Message</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {stations.map((s) => (
                    <tr key={s.id}>
                      <td className="font-mono-tabular font-medium">{s.id}</td>
                      <td>{s.name} ({s.city ? `${s.city}, ` : ""}{s.state})</td>
                      <td className="font-mono-tabular text-sm">
                        {s.latitude.toFixed(2)}°N, {s.longitude.toFixed(2)}°E
                      </td>
                      <td className="font-label">
                        {s.is_simulated ? "Simulated [S]" : "Real [ESP32]"}
                      </td>
                      <td className="font-mono-tabular text-sm">{formatAge(s.last_seen)}</td>
                      <td className={`font-label ${s.status === "active" ? "text-[var(--ok)]" : "text-[var(--ink-2)]"}`}>
                        {s.status}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <dl className="md:hidden divide-y divide-[var(--rule-muted)] border-t border-b border-[var(--rule)]">
              {stations.map((s) => (
                <div key={s.id} className="py-3">
                  <dt className="font-mono-tabular font-semibold">
                    {s.id} — {s.name}
                  </dt>
                  <dd className="text-sm text-[var(--ink-2)] mt-1">
                    {s.city ? `${s.city}, ` : ""}{s.state} · {s.is_simulated ? "Simulated [S]" : "Real"} · {formatAge(s.last_seen)} · {s.status}
                  </dd>
                </div>
              ))}
            </dl>
          </>
        )}
      </section>
    </BulletinShell>
  );
}
