"use client";
/**
 * MapContent — Leaflet map rendered client-side only.
 * Uses OpenStreetMap tiles (no API key needed).
 * Shows weather event markers with clustering and popups.
 */
import { useEffect, useRef, useState } from "react";
import type { MapFilters } from "@/app/map/page";

interface WeatherEvent {
  id: string; title: string; category: string; state: string; city?: string;
  latitude: number; longitude: number; severity: number;
  verification_status: string; credibility_score: number;
  description?: string; report_count: number; created_at: string;
}

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const CATEGORY_COLORS: Record<string, string> = {
  Rainfall: "#3b82f6", Thunderstorm: "#7c3aed", Flood: "#0891b2",
  Heatwave: "#dc2626", Fog: "#94a3b8", DustStorm: "#d97706", StrongWind: "#0d9488",
};
const CATEGORY_ICONS: Record<string, string> = {
  Rainfall: "🌧️", Thunderstorm: "⛈️", Flood: "🌊",
  Heatwave: "🌡️", Fog: "🌫️", DustStorm: "🌪️", StrongWind: "💨",
};
const SEVERITY_LABELS = ["", "Low", "Moderate", "High", "Severe", "Extreme"];

function buildQuery(filters: MapFilters) {
  const p = new URLSearchParams({ page: "1", page_size: "200" });
  if (filters.state) p.set("state", filters.state);
  if (filters.category) p.set("category", filters.category);
  if (filters.status) p.set("verification_status", filters.status);
  if (filters.minSeverity) p.set("min_severity", filters.minSeverity);
  return p.toString();
}

export default function MapContent({
  filters, onEventCountChange,
}: { filters: MapFilters; onEventCountChange: (n: number) => void }) {
  const mapRef = useRef<HTMLDivElement>(null);
  const leafletRef = useRef<any>(null);
  const layerGroupRef = useRef<any>(null);
  const [error, setError] = useState<string | null>(null);

  // Initialise Leaflet once (safe under React 18 StrictMode double-invoke)
  useEffect(() => {
    if (leafletRef.current || !mapRef.current) return;
    let cancelled = false;

    import("leaflet").then((L) => {
      if (cancelled || !mapRef.current || leafletRef.current) return;
      if ((mapRef.current as any)._leaflet_id) return;

      // Fix default marker icon path broken by webpack
      delete (L.Icon.Default.prototype as any)._getIconUrl;
      L.Icon.Default.mergeOptions({
        iconRetinaUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png",
        iconUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png",
        shadowUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png",
      });

      const map = L.map(mapRef.current, {
        center: [22.5, 82.0], zoom: 5, minZoom: 4, maxZoom: 15,
        zoomControl: true,
      });

      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
        maxZoom: 19,
      }).addTo(map);

      layerGroupRef.current = L.layerGroup().addTo(map);
      leafletRef.current = { map, L };
      fetchAndPlot();
    });

    return () => {
      cancelled = true;
      if (leafletRef.current) {
        leafletRef.current.map.remove();
        leafletRef.current = null;
        layerGroupRef.current = null;
      }
    };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Load events whenever filters change
  useEffect(() => {
    if (!leafletRef.current) {
      // Map not ready yet — retry after short delay
      const t = setTimeout(() => fetchAndPlot(), 600);
      return () => clearTimeout(t);
    }
    fetchAndPlot();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filters]);

  async function fetchAndPlot() {
    if (!leafletRef.current) return;
    const { map, L } = leafletRef.current;
    const lg = layerGroupRef.current;

    try {
      const res = await fetch(`${API_BASE}/api/v1/weather/events?${buildQuery(filters)}`);
      if (!res.ok) throw new Error("API error");
      const data = await res.json();
      const events: WeatherEvent[] = data.items ?? [];
      onEventCountChange(events.length);

      lg.clearLayers();

      events.forEach((ev) => {
        if (!ev.latitude || !ev.longitude) return;
        const color = CATEGORY_COLORS[ev.category] ?? "#64748b";
        const icon_char = CATEGORY_ICONS[ev.category] ?? "🌤️";
        const radius = 8 + ev.severity * 3;

        // Custom div icon
        const divIcon = L.divIcon({
          className: "",
          html: `<div style="
            width:${radius * 2}px; height:${radius * 2}px;
            background:${color}22; border:2px solid ${color};
            border-radius:50%; display:flex; align-items:center;
            justify-content:center; font-size:${radius * 0.9}px;
            box-shadow:0 0 ${ev.severity > 3 ? 8 : 4}px ${color}66;
          ">${icon_char}</div>`,
          iconSize: [radius * 2, radius * 2],
          iconAnchor: [radius, radius],
        });

        const credPct = Math.round((ev.credibility_score ?? 0) * 100);
        const statusBadge = ev.verification_status === "accepted"
          ? '<span style="color:#4ade80">✓ Verified</span>'
          : ev.verification_status === "flagged"
          ? '<span style="color:#f87171">⚑ Flagged</span>'
          : '<span style="color:#fbbf24">⏳ Pending</span>';

        const popup = L.popup({ maxWidth: 280, className: "nwip-popup" }).setContent(`
          <div style="font-family:system-ui;padding:4px">
            <div style="font-size:13px;font-weight:600;color:#f1f5f9;margin-bottom:6px">
              ${icon_char} ${ev.title}
            </div>
            <div style="font-size:11px;color:#94a3b8;margin-bottom:8px">
              📍 ${ev.city ? ev.city + ", " : ""}${ev.state}
            </div>
            ${ev.description ? `<div style="font-size:11px;color:#cbd5e1;margin-bottom:8px;line-height:1.5">${ev.description.slice(0, 120)}${ev.description.length > 120 ? "…" : ""}</div>` : ""}
            <div style="display:flex;gap:12px;font-size:11px;color:#94a3b8;margin-bottom:6px">
              <span>📊 ${SEVERITY_LABELS[ev.severity] ?? ""} severity</span>
              <span>📝 ${ev.report_count} report${ev.report_count !== 1 ? "s" : ""}</span>
            </div>
            <div style="font-size:11px;margin-bottom:8px">${statusBadge} · Credibility: ${credPct}%</div>
            <a href="/events/${ev.id}" style="font-size:11px;color:#60a5fa;text-decoration:none">View full details →</a>
          </div>
        `);

        L.marker([ev.latitude, ev.longitude], { icon: divIcon })
          .bindPopup(popup)
          .addTo(lg);
      });
    } catch (e) {
      setError("Could not load events — is the backend running?");
      onEventCountChange(0);
    }
  }

  return (
    <div className="relative w-full h-full">
      {/* Leaflet CSS */}
      <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
      <style>{`
        .leaflet-container { background: #0f172a !important; }
        .leaflet-tile { filter: brightness(0.75) saturate(0.6) !important; }
        .nwip-popup .leaflet-popup-content-wrapper {
          background: #1e293b !important; border: 1px solid #334155 !important;
          border-radius: 10px !important; color: #f1f5f9 !important; box-shadow: 0 8px 32px rgba(0,0,0,0.5) !important;
        }
        .nwip-popup .leaflet-popup-tip { background: #1e293b !important; }
        .leaflet-control-zoom a { background: #1e293b !important; color: #f1f5f9 !important; border-color: #334155 !important; }
      `}</style>
      <div ref={mapRef} className="w-full h-full" />
      {error && (
        <div className="absolute top-4 left-1/2 -translate-x-1/2 z-[1000] bg-red-900/80 border border-red-700 text-red-200 text-xs px-4 py-2 rounded-lg">
          {error}
        </div>
      )}
    </div>
  );
}
