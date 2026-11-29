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

interface MapContentProps {
  events: MapEventItem[];
  stations?: MapStationItem[];
  selectedCategory?: string;
  heightClass?: string;
}

// Simplified India coastline & border coordinates [lat, lon] for paper synoptic chart
const INDIA_OUTLINE: [number, number][] = [
  [35.5, 74.5], [35.0, 77.8], [32.7, 79.0], [31.1, 78.9], [30.1, 80.3],
  [28.8, 80.1], [27.5, 83.2], [26.8, 87.9], [27.9, 88.9], [27.3, 91.6],
  [28.2, 95.8], [27.1, 97.1], [24.5, 94.3], [22.1, 92.9], [23.8, 91.2],
  [25.1, 89.8], [22.2, 89.0], [21.6, 87.5], [19.8, 85.9], [17.7, 83.3],
  [15.8, 80.9], [13.1, 80.3], [10.3, 79.9], [8.1, 77.5], [9.9, 76.2],
  [12.9, 74.8], [15.4, 73.8], [19.1, 72.8], [21.1, 72.6], [20.7, 70.9],
  [22.4, 69.0], [23.7, 68.5], [24.7, 71.0], [26.8, 70.2], [29.9, 73.9],
  [32.4, 74.6], [35.5, 74.5],
];

const REFERENCE_CITIES: { name: string; lat: number; lon: number }[] = [
  { name: "DELHI", lat: 28.61, lon: 77.21 },
  { name: "MUMBAI", lat: 19.08, lon: 72.88 },
  { name: "CHENNAI", lat: 13.08, lon: 80.27 },
  { name: "KOLKATA", lat: 22.57, lon: 88.36 },
  { name: "BENGALURU", lat: 12.97, lon: 77.59 },
  { name: "HYDERABAD", lat: 17.39, lon: 78.49 },
  { name: "AHMEDABAD", lat: 23.02, lon: 72.57 },
  { name: "JAIPUR", lat: 26.91, lon: 75.79 },
];

export default function MapContent({
  events,
  stations = [],
  selectedCategory = "",
  heightClass = "h-[460px] lg:h-[540px]",
}: MapContentProps) {
  const mapRef = useRef<HTMLDivElement>(null);
  const mapInstance = useRef<any>(null);
  const [mapReady, setMapReady] = useState(false);

  useEffect(() => {
    if (!mapRef.current) return;
    let cancelled = false;

    import("leaflet").then((L) => {
      if (cancelled || !mapRef.current) return;

      const container = mapRef.current as any;
      if (container._leaflet_id || mapInstance.current) {
        return;
      }

      const map = L.map(mapRef.current, {
        center: [22.2, 82.0],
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
          [[lat, 66], [lat, 99]],
          { color: "#8A8676", weight: 0.5, dashArray: "2 4", opacity: 0.6, interactive: false }
        ).addTo(gratGroup);
        L.marker([lat, 66.4], {
          interactive: false,
          icon: L.divIcon({
            className: "",
            html: `<span style="font-family:var(--font-mono),monospace;font-size:10px;color:#4A4A42;">${lat}°N</span>`,
          }),
        }).addTo(gratGroup);
      }
      for (let lon = 68; lon <= 96; lon += 4) {
        L.polyline(
          [[6, lon], [37, lon]],
          { color: "#8A8676", weight: 0.5, dashArray: "2 4", opacity: 0.6, interactive: false }
        ).addTo(gratGroup);
        L.marker([6.6, lon], {
          interactive: false,
          icon: L.divIcon({
            className: "",
            html: `<span style="font-family:var(--font-mono),monospace;font-size:10px;color:#4A4A42;">${lon}°E</span>`,
          }),
        }).addTo(gratGroup);
      }

      // Custom paper landmass polygon
      L.polygon(INDIA_OUTLINE, {
        color: "#8A8676",
        weight: 1.2,
        fillColor: "#F2EEE3",
        fillOpacity: 1,
        interactive: false,
      }).addTo(map);

      // Reference city labels in Archivo Narrow
      for (const c of REFERENCE_CITIES) {
        L.marker([c.lat, c.lon], {
          interactive: false,
          icon: L.divIcon({
            className: "",
            iconSize: [80, 14],
            iconAnchor: [-4, 7],
            html: `<span style="font-family:var(--font-label),sans-serif;font-size:10px;letter-spacing:0.06em;color:#4A4A42;">${c.name}</span>`,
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
      // Clear previous dynamic overlay layers
      map.eachLayer((layer: any) => {
        if (layer.options?.pane === "markerPane" || layer.options?.className === "nwip-dynamic") {
          if (layer.options?.className === "nwip-dynamic" || layer._icon) {
            // Keep graticule/city static markers by checking custom option
            if (layer.options?.isDynamic) {
              map.removeLayer(layer);
            }
          }
        }
      });

      // Optional temperature isolines in --iso (#2B5C8A) ONLY if >= 3 stations report temperature
      const tempStations = stations.filter(
        (s) => typeof s.temperature === "number" && !Number.isNaN(s.temperature)
      );
      if (tempStations.length >= 3) {
        const sorted = [...tempStations].sort((a, b) => a.longitude - b.longitude);
        const isoCoords = sorted.map((s) => [s.latitude, s.longitude] as [number, number]);
        L.polyline(isoCoords, {
          color: "#2B5C8A",
          weight: 1,
          dashArray: "4 3",
          opacity: 0.85,
          interactive: false,
          className: "nwip-dynamic",
          ...({ isDynamic: true } as any),
        }).addTo(map);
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
  }, [events, stations, selectedCategory, mapReady]);

  return (
    <div className="border border-[var(--rule)] bg-[var(--water)] overflow-hidden relative">
      <div ref={mapRef} className={`w-full ${heightClass}`} />
    </div>
  );
}
