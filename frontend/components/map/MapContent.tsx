"use client";
import { useEffect, useRef, useState } from "react";
import type * as LeafletNS from "leaflet";
import "leaflet/dist/leaflet.css";

export interface MapEventItem {
  id: string;
  title: string;
  category: string;
  state: string;
  city?: string | null;
  latitude: number;
  longitude: number;
  severity: number;
  credibility_score: number;
  report_count: number;
  source_count?: number;
  updated_at?: string;
}

export interface MapStationItem {
  id: string;
  name: string;
  state: string;
  city?: string | null;
  latitude: number | null;
  longitude: number | null;
  status: string;
  is_simulated: boolean;
  last_seen?: string | null;
  temperature?: number | null;
  wind_speed?: number | null;
}

export interface MapApiReadingItem {
  id: string;
  provider: string;
  city: string | null;
  state: string | null;
  latitude: number | null;
  longitude: number | null;
  temperature: number | null;
  humidity: number | null;
  pressure: number | null;
  wind_speed: number | null;
  weather_condition: string | null;
  recorded_at: string | null;
}

interface MapContentProps {
  events: MapEventItem[];
  stations?: MapStationItem[];
  apiReadings?: MapApiReadingItem[];
  selectedCategory?: string;
  heightClass?: string;
}

interface GeoFeatureProps {
  iso?: string;
  name?: string;
}

interface GeoFeatureCollection {
  type: "FeatureCollection";
  features: GeoJSON.Feature<GeoJSON.Geometry, GeoFeatureProps>[];
}

const REFERENCE_CITIES: { name: string; lat: number; lon: number; anchor: [number, number] }[] = [
  { name: "DELHI", lat: 28.61, lon: 77.21, anchor: [-6, 6] },
  { name: "MUMBAI", lat: 19.08, lon: 72.88, anchor: [48, 6] },
  { name: "CHENNAI", lat: 13.08, lon: 80.27, anchor: [-6, 6] },
  { name: "KOLKATA", lat: 22.57, lon: 88.36, anchor: [-6, 6] },
  { name: "BENGALURU", lat: 12.97, lon: 77.59, anchor: [66, 6] },
  { name: "HYDERABAD", lat: 17.39, lon: 78.49, anchor: [-6, 6] },
  { name: "AHMEDABAD", lat: 23.02, lon: 72.57, anchor: [64, 6] },
  { name: "JAIPUR", lat: 26.91, lon: 75.79, anchor: [46, 6] },
];

export default function MapContent({
  events,
  stations = [],
  apiReadings = [],
  selectedCategory = "",
  heightClass = "h-[440px] lg:h-[520px]",
}: MapContentProps) {
  const mapRef = useRef<HTMLDivElement>(null);
  const mapInstance = useRef<LeafletNS.Map | null>(null);
  const dynamicGroupRef = useRef<LeafletNS.LayerGroup | null>(null);
  const [mapReady, setMapReady] = useState(false);

  useEffect(() => {
    if (!mapRef.current) return;
    let cancelled = false;

    Promise.all([
      import("leaflet"),
      fetch("/geo/south_asia.geojson").then((r) =>
        r.ok ? (r.json() as Promise<GeoFeatureCollection>) : null
      ),
    ]).then(([L, geojson]) => {
      if (cancelled || !mapRef.current) return;

      const container = mapRef.current as HTMLDivElement & { _leaflet_id?: number };
      if (container._leaflet_id || mapInstance.current) return;

      const map = L.map(mapRef.current, {
        center: [22.2, 81.5],
        zoom: 4.5,
        zoomSnap: 0.5,
        minZoom: 4,
        maxZoom: 10,
        zoomControl: true,
        attributionControl: false,
      });

      mapInstance.current = map;
      dynamicGroupRef.current = L.layerGroup().addTo(map);

      // Subtle lat/lon graticule
      const gratGroup = L.layerGroup().addTo(map);
      for (let lat = 8; lat <= 36; lat += 4) {
        L.polyline(
          [
            [lat, 64],
            [lat, 100],
          ],
          { color: "#94a3b8", weight: 0.5, dashArray: "2 4", opacity: 0.5, interactive: false }
        ).addTo(gratGroup);
      }
      for (let lon = 68; lon <= 96; lon += 4) {
        L.polyline(
          [
            [5, lon],
            [38, lon],
          ],
          { color: "#94a3b8", weight: 0.5, dashArray: "2 4", opacity: 0.5, interactive: false }
        ).addTo(gratGroup);
      }

      if (geojson) {
        L.geoJSON<GeoFeatureProps>(geojson, {
          interactive: false,
          style: (feature) => {
            const isIndia = feature?.properties?.iso === "IND";
            return isIndia
              ? {
                  color: "#334155",
                  weight: 1.2,
                  fillColor: "#ffffff",
                  fillOpacity: 1,
                }
              : {
                  color: "#94a3b8",
                  weight: 0.75,
                  dashArray: "3 3",
                  fillColor: "#f1f5f9",
                  fillOpacity: 0.9,
                };
          },
        }).addTo(map);
      }

      for (const c of REFERENCE_CITIES) {
        L.marker([c.lat, c.lon], {
          interactive: false,
          icon: L.divIcon({
            className: "",
            iconSize: [72, 12],
            iconAnchor: c.anchor,
            html: `<span style="font-family:var(--font-sans),sans-serif;font-size:9px;font-weight:600;letter-spacing:0.05em;color:#64748b;white-space:nowrap;">${c.name}</span>`,
          }),
        }).addTo(map);
      }

      setMapReady(true);
    });

    return () => {
      cancelled = true;
      setMapReady(false);
      if (mapInstance.current) {
        mapInstance.current.remove();
        mapInstance.current = null;
      }
      dynamicGroupRef.current = null;
    };
  }, []);

  useEffect(() => {
    const group = dynamicGroupRef.current;
    if (!group || !mapReady) return;

    import("leaflet").then((L) => {
      group.clearLayers();

      // Real OpenWeatherMap city temperatures
      const validApi = apiReadings.filter(
        (r): r is MapApiReadingItem & { latitude: number; longitude: number; temperature: number } =>
          r.latitude !== null && r.longitude !== null && typeof r.temperature === "number"
      );

      for (const r of validApi) {
        const marker = L.marker([r.latitude, r.longitude], {
          icon: L.divIcon({
            className: "",
            iconSize: [34, 16],
            iconAnchor: [17, 16],
            html: `<span style="font-family:var(--font-mono),monospace;font-size:10px;font-weight:600;color:#1d4ed8;background:rgba(255,255,255,0.9);border:1px solid #bfdbfe;border-radius:4px;padding:0 3px;">${Math.round(r.temperature)}°</span>`,
          }),
        }).addTo(group);

        marker.bindPopup(
          `<div style="font-family:var(--font-sans),sans-serif;font-size:13px;min-width:170px;">
            <div style="font-size:10px;font-weight:600;text-transform:uppercase;color:#1d4ed8;">OpenWeatherMap · Live API</div>
            <div style="font-weight:600;margin:2px 0;">${r.city ?? "—"}, ${r.state ?? "—"}</div>
            <div style="font-family:var(--font-mono),monospace;font-size:12px;">
              ${r.temperature.toFixed(1)}°C · ${r.humidity ?? "—"}% · ${r.pressure ?? "—"} hPa
            </div>
          </div>`
        );
      }

      // Stations: real = solid blue dot, simulated = hollow slate dot + SIM
      for (const st of stations) {
        if (st.latitude === null || st.longitude === null) continue;
        const svg = st.is_simulated
          ? `<svg width="32" height="18" viewBox="0 0 32 18" xmlns="http://www.w3.org/2000/svg">
               <circle cx="8" cy="9" r="4" fill="#ffffff" stroke="#64748b" stroke-width="1.5"/>
               <text x="14" y="12" font-family="JetBrains Mono, monospace" font-size="8" fill="#64748b">SIM</text>
             </svg>`
          : `<svg width="18" height="18" viewBox="0 0 18 18" xmlns="http://www.w3.org/2000/svg">
               <circle cx="9" cy="9" r="5" fill="#1d4ed8" stroke="#ffffff" stroke-width="1.5"/>
             </svg>`;

        const marker = L.marker([st.latitude, st.longitude], {
          icon: L.divIcon({
            className: "",
            iconSize: [32, 18],
            iconAnchor: [8, 9],
            html: svg,
          }),
        }).addTo(group);

        marker.bindPopup(
          `<div style="font-family:var(--font-sans),sans-serif;font-size:13px;min-width:160px;">
            <div style="font-size:10px;font-weight:600;text-transform:uppercase;color:${st.is_simulated ? "#64748b" : "#1d4ed8"};">
              Station ${st.id} · ${st.is_simulated ? "SIMULATED" : "LIVE HARDWARE"}
            </div>
            <div style="font-weight:600;margin:2px 0;">${st.city || st.name}</div>
            <div style="font-size:12px;color:#475569;">${st.state} · ${st.status}</div>
          </div>`
        );
      }

      // Events
      const visibleEvents = selectedCategory
        ? events.filter((e) => e.category === selectedCategory)
        : events;

      for (const ev of visibleEvents) {
        if (ev.latitude == null || ev.longitude == null) continue;
        const color = ev.severity >= 4 ? "#dc2626" : ev.severity === 3 ? "#d97706" : "#1d4ed8";
        const marker = L.marker([ev.latitude, ev.longitude], {
          icon: L.divIcon({
            className: "",
            iconSize: [14, 14],
            iconAnchor: [7, 7],
            html: `<svg width="14" height="14" viewBox="0 0 14 14"><rect x="2" y="2" width="10" height="10" rx="2" fill="${color}" stroke="#ffffff" stroke-width="1.5"/></svg>`,
          }),
        }).addTo(group);

        marker.bindPopup(
          `<div style="font-family:var(--font-sans),sans-serif;font-size:13px;min-width:190px;">
            <div style="font-size:10px;font-weight:600;text-transform:uppercase;color:${color};">
              ${ev.category} · Severity ${ev.severity}/5
            </div>
            <div style="font-weight:600;margin:3px 0;">${ev.title}</div>
            <div style="font-family:var(--font-mono),monospace;font-size:11px;color:#64748b;">
              ${ev.latitude.toFixed(2)}°N, ${ev.longitude.toFixed(2)}°E · ${ev.report_count} reports
            </div>
            <a href="/events/${ev.id}" style="display:inline-block;margin-top:4px;font-size:12px;color:#1d4ed8;font-weight:500;">View details</a>
          </div>`
        );
      }
    });
  }, [events, stations, apiReadings, selectedCategory, mapReady]);

  return (
    <div className="border border-slate-200 dark:border-slate-800 rounded-md bg-slate-100 dark:bg-slate-900 overflow-hidden relative">
      <div ref={mapRef} className={`w-full ${heightClass}`} />
    </div>
  );
}
