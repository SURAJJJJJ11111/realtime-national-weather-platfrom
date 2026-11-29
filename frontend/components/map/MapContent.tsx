"use client";
import { useEffect, useRef, useState } from "react";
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
  latitude: number;
  longitude: number;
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
  heightClass = "h-[460px] lg:h-[540px]",
}: MapContentProps) {
  const mapRef = useRef<HTMLDivElement>(null);
  const mapInstance = useRef<any>(null);
  const [mapReady, setMapReady] = useState(false);

  useEffect(() => {
    if (!mapRef.current) return;
    let cancelled = false;

    Promise.all([
      import("leaflet"),
      fetch("/geo/south_asia.geojson").then((r) => (r.ok ? r.json() : null)),
    ]).then(([L, geojson]) => {
      if (cancelled || !mapRef.current) return;

      const container = mapRef.current as any;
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

      // Graticule lines (every 4 degrees)
      const gratGroup = L.layerGroup().addTo(map);
      for (let lat = 8; lat <= 36; lat += 4) {
        L.polyline(
          [[lat, 64], [lat, 100]],
          { color: "#8A8676", weight: 0.5, dashArray: "2 4", opacity: 0.55, interactive: false }
        ).addTo(gratGroup);
        L.marker([lat, 65.5], {
          interactive: false,
          icon: L.divIcon({
            className: "",
            html: `<span style="font-family:var(--font-mono),monospace;font-size:10px;color:#4A4A42;">${lat}°N</span>`,
          }),
        }).addTo(gratGroup);
      }
      for (let lon = 68; lon <= 96; lon += 4) {
        L.polyline(
          [[5, lon], [38, lon]],
          { color: "#8A8676", weight: 0.5, dashArray: "2 4", opacity: 0.55, interactive: false }
        ).addTo(gratGroup);
        L.marker([6.2, lon], {
          interactive: false,
          icon: L.divIcon({
            className: "",
            html: `<span style="font-family:var(--font-mono),monospace;font-size:10px;color:#4A4A42;">${lon}°E</span>`,
          }),
        }).addTo(gratGroup);
      }

      // Natural Earth 50m South Asia GeoJSON basemap
      if (geojson) {
        L.geoJSON(geojson, {
          interactive: false,
          style: (feature: any) => {
            const isIndia = feature?.properties?.iso === "IND";
            return isIndia
              ? {
                  color: "#1A1A17",
                  weight: 1.15,
                  fillColor: "#F2EEE3",
                  fillOpacity: 1,
                }
              : {
                  color: "#8A8676",
                  weight: 0.75,
                  dashArray: "3 3",
                  fillColor: "#E9E4D6",
                  fillOpacity: 0.85,
                };
          },
        }).addTo(map);
      }

      // Reference city labels in Archivo Narrow
      for (const c of REFERENCE_CITIES) {
        L.marker([c.lat, c.lon], {
          interactive: false,
          icon: L.divIcon({
            className: "",
            iconSize: [72, 12],
            iconAnchor: c.anchor,
            html: `<span style="font-family:var(--font-label),sans-serif;font-size:9px;letter-spacing:0.06em;color:#4A4A42;white-space:nowrap;">${c.name}</span>`,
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
    };
  }, []);

  useEffect(() => {
    const map = mapInstance.current;
    if (!map || !mapReady) return;

    import("leaflet").then((L) => {
      map.eachLayer((layer: any) => {
        if (layer.options?.isDynamic) {
          map.removeLayer(layer);
        }
      });

      // Plot real OpenWeatherMap API temperature readings + optional --iso isotherm line
      const validApi = apiReadings.filter(
        (r) => r.latitude != null && r.longitude != null && typeof r.temperature === "number"
      );
      if (validApi.length >= 3) {
        const sorted = [...validApi].sort((a, b) => (a.longitude ?? 0) - (b.longitude ?? 0));
        L.polyline(
          sorted.map((r) => [r.latitude!, r.longitude!] as [number, number]),
          {
            color: "#2B5C8A",
            weight: 1,
            dashArray: "4 3",
            opacity: 0.65,
            interactive: false,
            ...({ isDynamic: true } as any),
          }
        ).addTo(map);
      }

      for (const r of validApi) {
        const marker = L.marker([r.latitude!, r.longitude!], {
          ...({ isDynamic: true } as any),
          icon: L.divIcon({
            className: "",
            iconSize: [34, 14],
            iconAnchor: [17, 16],
            html: `<span style="font-family:var(--font-mono),monospace;font-size:10px;font-weight:600;color:#2B5C8A;background:rgba(242,238,227,0.85);padding:0 2px;">${Math.round(r.temperature!)}°</span>`,
          }),
        }).addTo(map);

        marker.bindPopup(
          `<div style="font-family:var(--font-serif),serif;font-size:13px;min-width:170px;">
            <div style="font-family:var(--font-label),sans-serif;font-size:11px;letter-spacing:0.06em;text-transform:uppercase;color:#2B5C8A;">
              OPENWEATHERMAP (REAL API)
            </div>
            <div style="font-weight:600;margin:2px 0;">${r.city ?? ""}, ${r.state ?? ""}</div>
            <div style="font-family:var(--font-mono),monospace;font-size:12px;">
              ${r.temperature?.toFixed(1)}°C · ${r.humidity ?? "—"}% RH · ${r.pressure ?? "—"} hPa
            </div>
            <div style="font-size:12px;color:#4A4A42;">${r.weather_condition ?? ""}</div>
          </div>`
        );
      }

      // Station markers (real = filled dot + stem; simulated = hollow dot + "S")
      for (const st of stations) {
        if (st.latitude == null || st.longitude == null) continue;
        const svg = st.is_simulated
          ? `<svg width="26" height="18" viewBox="0 0 26 18" xmlns="http://www.w3.org/2000/svg">
               <circle cx="8" cy="9" r="4" fill="#F2EEE3" stroke="#1A1A17" stroke-width="1.3"/>
               <text x="14" y="12" font-family="IBM Plex Mono, monospace" font-size="9" fill="#4A4A42">S</text>
             </svg>`
          : `<svg width="22" height="18" viewBox="0 0 22 18" xmlns="http://www.w3.org/2000/svg">
               <line x1="8" y1="9" x2="17" y2="4" stroke="#1A1A17" stroke-width="1.3"/>
               <circle cx="8" cy="9" r="4" fill="#1A1A17"/>
             </svg>`;

        const marker = L.marker([st.latitude, st.longitude], {
          ...({ isDynamic: true } as any),
          icon: L.divIcon({
            className: "",
            iconSize: [26, 18],
            iconAnchor: [8, 9],
            html: svg,
          }),
        }).addTo(map);

        marker.bindPopup(
          `<div style="font-family:var(--font-serif),serif;font-size:13px;min-width:160px;">
            <div style="font-family:var(--font-label),sans-serif;font-size:11px;letter-spacing:0.06em;text-transform:uppercase;color:#4A4A42;">
              STATION ${st.id} ${st.is_simulated ? "(SIMULATED)" : "(REAL)"}
            </div>
            <div style="font-weight:600;margin:2px 0;">${st.name}</div>
            <div style="font-family:var(--font-mono),monospace;font-size:12px;">
              ${st.city ?? st.state} · ${st.status.toUpperCase()}
            </div>
          </div>`
        );
      }

      // Event severity glyphs: Watch = circle, Warning = triangle, Critical = filled square
      const visibleEvents = selectedCategory
        ? events.filter((e) => e.category === selectedCategory)
        : events;

      for (const ev of visibleEvents) {
        if (ev.latitude == null || ev.longitude == null) continue;
        let glyph = "";
        if (ev.severity >= 4) {
          glyph = `<svg width="14" height="14" viewBox="0 0 14 14"><rect x="2" y="2" width="10" height="10" fill="#C8321B" stroke="#1A1A17" stroke-width="1"/></svg>`;
        } else if (ev.severity === 3) {
          glyph = `<svg width="16" height="14" viewBox="0 0 16 14"><polygon points="8,1 15,13 1,13" fill="#B7791F" stroke="#1A1A17" stroke-width="1"/></svg>`;
        } else {
          glyph = `<svg width="14" height="14" viewBox="0 0 14 14"><circle cx="7" cy="7" r="5" fill="#F2EEE3" stroke="#1A1A17" stroke-width="1.5"/></svg>`;
        }

        const marker = L.marker([ev.latitude, ev.longitude], {
          ...({ isDynamic: true } as any),
          icon: L.divIcon({
            className: "",
            iconSize: [16, 16],
            iconAnchor: [8, 8],
            html: glyph,
          }),
        }).addTo(map);

        marker.bindPopup(
          `<div style="font-family:var(--font-serif),serif;font-size:13px;min-width:190px;">
            <div style="font-family:var(--font-label),sans-serif;font-size:11px;letter-spacing:0.06em;text-transform:uppercase;color:${ev.severity >= 4 ? "#C8321B" : "#4A4A42"};">
              ${ev.category} · SEVERITY ${ev.severity}/5
            </div>
            <div style="font-weight:600;margin:3px 0;">${ev.title}</div>
            <div style="font-family:var(--font-mono),monospace;font-size:11px;color:#4A4A42;">
              ${ev.latitude.toFixed(2)}°N, ${ev.longitude.toFixed(2)}°E · ${ev.report_count} reports
            </div>
            <a href="/events/${ev.id}" style="display:inline-block;margin-top:4px;font-size:12px;color:#1A1A17;">Open bulletin entry</a>
          </div>`
        );
      }
    });
  }, [events, stations, apiReadings, selectedCategory, mapReady]);

  return (
    <div className="border border-[var(--rule)] bg-[var(--water)] overflow-hidden relative">
      <div ref={mapRef} className={`w-full ${heightClass}`} />
    </div>
  );
}
