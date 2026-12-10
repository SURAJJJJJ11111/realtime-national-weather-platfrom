"use client";
import { useEffect, useRef, useState } from "react";
import type * as LeafletNS from "leaflet";
import "leaflet/dist/leaflet.css";

export type MapLayerType = "temperature" | "rainfall" | "humidity" | "wind" | "alerts";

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
  rain_1h?: number | null;
  weather_condition: string | null;
  recorded_at: string | null;
}

interface MapContentProps {
  events: MapEventItem[];
  stations?: MapStationItem[];
  apiReadings?: MapApiReadingItem[];
  selectedCategory?: string;
  selectedState?: string;
  selectedCity?: string;
  activeLayer?: MapLayerType;
  showHeatmap?: boolean;
  onStateChange?: (state: string) => void;
  heightClass?: string;
}

interface GeoFeatureProps {
  iso?: string;
  name?: string;
  label_lat?: number;
  label_lon?: number;
}

interface GeoFeatureCollection {
  type: "FeatureCollection";
  features: GeoJSON.Feature<GeoJSON.Geometry, GeoFeatureProps>[];
}

const PRIORITY_CITIES = new Set([
  "Delhi", "Mumbai", "Kolkata", "Chennai", "Bangalore", "Hyderabad", "Ahmedabad",
  "Jaipur", "Lucknow", "Patna", "Bhopal", "Bhubaneswar", "Guwahati", "Srinagar",
  "Leh", "Chandigarh", "Shimla", "Dehradun", "Raipur", "Ranchi", "Panaji", "Kochi",
  "Visakhapatnam", "Itanagar", "Imphal", "Shillong", "Aizawl", "Kohima", "Agartala",
  "Gangtok", "Puducherry", "Port Blair", "Kavaratti", "Daman",
]);

const SMALL_UTS = new Set([
  "Chandigarh",
  "Delhi",
  "Puducherry",
  "Dadra and Nagar Haveli and Daman and Diu",
  "Lakshadweep",
]);

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function tempToRgba(tempC: number, alpha: number): string {
  // 0°C -> #2563eb, 15°C -> #06b6d4, 25°C -> #eab308, 35°C -> #f97316, 42°C+ -> #dc2626
  const t = Math.max(0, Math.min(45, tempC));
  let r = 37;
  let g = 99;
  let b = 235;
  if (t < 15) {
    const f = t / 15;
    r = Math.round(37 + (6 - 37) * f);
    g = Math.round(99 + (182 - 99) * f);
    b = Math.round(235 + (212 - 235) * f);
  } else if (t < 25) {
    const f = (t - 15) / 10;
    r = Math.round(6 + (234 - 6) * f);
    g = Math.round(182 + (179 - 182) * f);
    b = Math.round(212 + (8 - 212) * f);
  } else if (t < 35) {
    const f = (t - 25) / 10;
    r = Math.round(234 + (249 - 234) * f);
    g = Math.round(179 + (115 - 179) * f);
    b = Math.round(8 + (22 - 8) * f);
  } else {
    const f = (t - 35) / 10;
    r = Math.round(249 + (220 - 249) * f);
    g = Math.round(115 + (38 - 115) * f);
    b = Math.round(22 + (38 - 22) * f);
  }
  return `rgba(${r},${g},${b},${alpha})`;
}

export default function MapContent({
  events,
  stations = [],
  apiReadings = [],
  selectedCategory = "",
  selectedState = "",
  selectedCity = "",
  activeLayer = "temperature",
  showHeatmap = false,
  onStateChange,
  heightClass = "h-[480px] lg:h-[560px]",
}: MapContentProps) {
  const mapRef = useRef<HTMLDivElement>(null);
  const heatCanvasRef = useRef<HTMLCanvasElement>(null);
  const mapInstance = useRef<LeafletNS.Map | null>(null);
  const dynamicGroupRef = useRef<LeafletNS.LayerGroup | null>(null);
  const labelGroupRef = useRef<LeafletNS.LayerGroup | null>(null);
  const indiaLayerRef = useRef<LeafletNS.GeoJSON<GeoFeatureProps> | null>(null);
  const indiaBoundsRef = useRef<LeafletNS.LatLngBounds | null>(null);
  const stateBoundsRef = useRef<Map<string, LeafletNS.LatLngBounds>>(new Map());
  const stateMetaRef = useRef<{ name: string; lat: number; lon: number }[]>([]);
  const [mapReady, setMapReady] = useState(false);
  const [zoomLevel, setZoomLevel] = useState<number>(4.5);
  const [viewTick, setViewTick] = useState<number>(0);

  const onStateChangeRef = useRef(onStateChange);
  onStateChangeRef.current = onStateChange;

  const apiReadingsRef = useRef(apiReadings);
  apiReadingsRef.current = apiReadings;

  const eventsRef = useRef(events);
  eventsRef.current = events;

  const activeStateRef = useRef(selectedState);
  activeStateRef.current = selectedState;

  useEffect(() => {
    if (!mapRef.current) return;
    let cancelled = false;
    let resizeObs: ResizeObserver | null = null;

    Promise.all([
      import("leaflet"),
      fetch("/geo/south_asia.geojson").then((r) =>
        r.ok ? (r.json() as Promise<GeoFeatureCollection>) : null
      ),
      fetch("/geo/india_states.geojson").then((r) =>
        r.ok ? (r.json() as Promise<GeoFeatureCollection>) : null
      ),
    ]).then(([L, southAsiaGeo, indiaStatesGeo]) => {
      if (cancelled || !mapRef.current) return;

      const container = mapRef.current as HTMLDivElement & { _leaflet_id?: number };
      if (container._leaflet_id || mapInstance.current) return;

      const map = L.map(mapRef.current, {
        center: [22.2, 82.0],
        zoom: 4.5,
        zoomSnap: 0.25,
        minZoom: 3.5,
        maxZoom: 11,
        zoomControl: true,
        attributionControl: false,
      });

      mapInstance.current = map;
      labelGroupRef.current = L.layerGroup().addTo(map);
      dynamicGroupRef.current = L.layerGroup().addTo(map);

      // Subtle lat/lon graticule
      const gratGroup = L.layerGroup().addTo(map);
      for (let lat = 6; lat <= 38; lat += 4) {
        L.polyline(
          [
            [lat, 64],
            [lat, 100],
          ],
          { color: "#94a3b8", weight: 0.4, dashArray: "2 4", opacity: 0.4, interactive: false }
        ).addTo(gratGroup);
      }
      for (let lon = 68; lon <= 98; lon += 4) {
        L.polyline(
          [
            [4, lon],
            [38, lon],
          ],
          { color: "#94a3b8", weight: 0.4, dashArray: "2 4", opacity: 0.4, interactive: false }
        ).addTo(gratGroup);
      }

      // Neighboring South Asian countries (non-India)
      if (southAsiaGeo) {
        const neighbors: GeoFeatureCollection = {
          type: "FeatureCollection",
          features: southAsiaGeo.features.filter((f) => f.properties?.iso !== "IND"),
        };
        L.geoJSON<GeoFeatureProps>(neighbors, {
          interactive: false,
          style: {
            color: "#cbd5e1",
            weight: 0.75,
            dashArray: "3 3",
            fillColor: "#f1f5f9",
            fillOpacity: 0.85,
          },
        }).addTo(map);
      }

      // 28 States + 8 UTs India GeoJSON
      if (indiaStatesGeo) {
        const stateBounds = new Map<string, LeafletNS.LatLngBounds>();
        const labels: { name: string; lat: number; lon: number }[] = [];

        const indiaLayer = L.geoJSON<GeoFeatureProps>(indiaStatesGeo, {
          style: {
            color: "#475569",
            weight: 0.9,
            fillColor: "#ffffff",
            fillOpacity: 1,
          },
          onEachFeature: (feature, layer) => {
            const stateName = feature.properties?.name;
            if (!stateName) return;
            if ("getBounds" in layer && typeof layer.getBounds === "function") {
              stateBounds.set(stateName.toLowerCase(), layer.getBounds());
            }
            if (
              typeof feature.properties?.label_lat === "number" &&
              typeof feature.properties?.label_lon === "number"
            ) {
              labels.push({
                name: stateName,
                lat: feature.properties.label_lat,
                lon: feature.properties.label_lon,
              });
            }

            layer.on("mouseover", () => {
              if ("setStyle" in layer && typeof layer.setStyle === "function") {
                layer.setStyle({
                  color: "#1d4ed8",
                  weight: 1.75,
                  fillColor: "#dbeafe",
                  fillOpacity: 0.85,
                });
              }
            });

            layer.on("mouseout", () => {
              const isSel = activeStateRef.current.toLowerCase() === stateName.toLowerCase();
              if ("setStyle" in layer && typeof layer.setStyle === "function") {
                layer.setStyle(
                  isSel
                    ? { color: "#1d4ed8", weight: 1.75, fillColor: "#eff6ff", fillOpacity: 1 }
                    : { color: "#475569", weight: 0.9, fillColor: "#ffffff", fillOpacity: 1 }
                );
              }
            });

            layer.on("click", (ev) => {
              onStateChangeRef.current?.(stateName);
              const stateReadings = apiReadingsRef.current.filter(
                (r) => (r.state ?? "").toLowerCase() === stateName.toLowerCase()
              );
              const stateEvents = eventsRef.current.filter(
                (e) => e.state.toLowerCase() === stateName.toLowerCase()
              );
              const temps = stateReadings
                .map((r) => r.temperature)
                .filter((t): t is number => typeof t === "number");
              const hums = stateReadings
                .map((r) => r.humidity)
                .filter((h): h is number => typeof h === "number");
              const winds = stateReadings
                .map((r) => r.wind_speed)
                .filter((w): w is number => typeof w === "number");

              const avgT = temps.length ? (temps.reduce((a, b) => a + b, 0) / temps.length).toFixed(1) : "—";
              const minT = temps.length ? Math.min(...temps).toFixed(1) : "—";
              const maxT = temps.length ? Math.max(...temps).toFixed(1) : "—";
              const avgH = hums.length ? Math.round(hums.reduce((a, b) => a + b, 0) / hums.length) : "—";
              const avgW = winds.length ? (winds.reduce((a, b) => a + b, 0) / winds.length).toFixed(1) : "—";

              const popupHtml = `
                <div style="font-family:var(--font-sans),sans-serif;font-size:12px;min-width:195px;">
                  <div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:0.04em;color:#1d4ed8;">State Summary</div>
                  <div style="font-size:14px;font-weight:700;margin:2px 0 6px;">${escapeHtml(stateName)}</div>
                  <div style="font-family:var(--font-mono),monospace;font-size:11px;line-height:1.55;">
                    <div>Districts reporting: <strong>${stateReadings.length}</strong></div>
                    <div>Temp avg: <strong>${avgT}°C</strong> (${minT}–${maxT}°C)</div>
                    <div>Humidity avg: <strong>${avgH}%</strong> · Wind: <strong>${avgW} km/h</strong></div>
                    <div>Active events: <strong>${stateEvents.length}</strong></div>
                  </div>
                </div>`;
              L.popup().setLatLng(ev.latlng).setContent(popupHtml).openOn(map);
            });
          },
        }).addTo(map);

        indiaLayerRef.current = indiaLayer;
        stateBoundsRef.current = stateBounds;
        stateMetaRef.current = labels;

        const fullBounds = indiaLayer.getBounds();
        if (fullBounds.isValid()) {
          indiaBoundsRef.current = fullBounds;
          map.fitBounds(fullBounds, { padding: [20, 20] });
        }
      }

      map.on("zoomend", () => {
        setZoomLevel(map.getZoom());
        setViewTick((t) => t + 1);
      });
      map.on("moveend", () => {
        setViewTick((t) => t + 1);
      });

      if (typeof ResizeObserver !== "undefined" && mapRef.current) {
        resizeObs = new ResizeObserver(() => {
          map.invalidateSize();
          if (!activeStateRef.current && indiaBoundsRef.current?.isValid()) {
            map.fitBounds(indiaBoundsRef.current, { padding: [20, 20] });
          }
          setViewTick((t) => t + 1);
        });
        resizeObs.observe(mapRef.current);
      }

      setZoomLevel(map.getZoom());
      setMapReady(true);
    });

    return () => {
      cancelled = true;
      resizeObs?.disconnect();
      setMapReady(false);
      if (mapInstance.current) {
        mapInstance.current.remove();
        mapInstance.current = null;
      }
      dynamicGroupRef.current = null;
      labelGroupRef.current = null;
      indiaLayerRef.current = null;
      indiaBoundsRef.current = null;
      stateBoundsRef.current.clear();
    };
  }, []);

  // State highlight & auto-fit viewport on state/city selection
  useEffect(() => {
    const map = mapInstance.current;
    const indiaLayer = indiaLayerRef.current;
    if (!map || !mapReady || !indiaLayer) return;

    indiaLayer.setStyle((feature) => {
      const name = (feature?.properties?.name ?? "").toLowerCase();
      const isSelected = Boolean(selectedState) && name === selectedState.toLowerCase();
      return isSelected
        ? { color: "#1d4ed8", weight: 1.75, fillColor: "#eff6ff", fillOpacity: 1 }
        : { color: "#475569", weight: 0.9, fillColor: "#ffffff", fillOpacity: 1 };
    });

    if (selectedCity) {
      const match =
        apiReadings.find(
          (r) =>
            (r.city ?? "").toLowerCase() === selectedCity.toLowerCase() &&
            r.latitude !== null &&
            r.longitude !== null
        ) ??
        stations.find(
          (s) =>
            (s.city ?? "").toLowerCase() === selectedCity.toLowerCase() &&
            s.latitude !== null &&
            s.longitude !== null
        );
      if (match && match.latitude !== null && match.longitude !== null) {
        map.setView([match.latitude, match.longitude], 7.5, { animate: true });
        return;
      }
    }

    if (selectedState) {
      const sb = stateBoundsRef.current.get(selectedState.toLowerCase());
      if (sb && sb.isValid()) {
        map.fitBounds(sb, { maxZoom: 7.5, padding: [28, 28], animate: true });
        return;
      }
    }

    if (indiaBoundsRef.current && indiaBoundsRef.current.isValid()) {
      map.fitBounds(indiaBoundsRef.current, { padding: [20, 20], animate: true });
    }
  }, [selectedState, selectedCity, mapReady, apiReadings, stations]);

  // Render state name labels
  useEffect(() => {
    const labelGroup = labelGroupRef.current;
    const map = mapInstance.current;
    if (!labelGroup || !map || !mapReady) return;

    import("leaflet").then((L) => {
      labelGroup.clearLayers();
      for (const st of stateMetaRef.current) {
        if (SMALL_UTS.has(st.name) && zoomLevel < 5.75 && st.name.toLowerCase() !== selectedState.toLowerCase()) {
          continue;
        }
        L.marker([st.lat, st.lon], {
          interactive: false,
          icon: L.divIcon({
            className: "",
            iconSize: [110, 14],
            iconAnchor: [55, 7],
            html: `<span style="display:block;text-align:center;font-family:var(--font-sans),sans-serif;font-size:9px;font-weight:600;letter-spacing:0.03em;color:#475569;text-shadow:0 0 3px #ffffff, 0 0 3px #ffffff;white-space:nowrap;pointer-events:none;">${escapeHtml(st.name)}</span>`,
          }),
        }).addTo(labelGroup);
      }
    });
  }, [zoomLevel, selectedState, mapReady]);

  // Render thermal heatmap canvas overlay
  useEffect(() => {
    const canvas = heatCanvasRef.current;
    const map = mapInstance.current;
    const host = mapRef.current;
    if (!canvas || !map || !host || !mapReady) return;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const w = host.clientWidth;
    const h = host.clientHeight;
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w;
      canvas.height = h;
    }
    ctx.clearRect(0, 0, w, h);

    if (!showHeatmap) return;

    const radius = Math.max(24, Math.min(64, zoomLevel * 8));
    for (const r of apiReadings) {
      if (r.latitude === null || r.longitude === null || typeof r.temperature !== "number") continue;
      if (selectedState && (r.state ?? "").toLowerCase() !== selectedState.toLowerCase()) continue;
      if (selectedCity && (r.city ?? "").toLowerCase() !== selectedCity.toLowerCase()) continue;

      const pt = map.latLngToContainerPoint([r.latitude, r.longitude]);
      if (pt.x < -radius || pt.y < -radius || pt.x > w + radius || pt.y > h + radius) continue;

      const grad = ctx.createRadialGradient(pt.x, pt.y, 0, pt.x, pt.y, radius);
      grad.addColorStop(0, tempToRgba(r.temperature, 0.36));
      grad.addColorStop(0.55, tempToRgba(r.temperature, 0.16));
      grad.addColorStop(1, tempToRgba(r.temperature, 0.0));
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, radius, 0, Math.PI * 2);
      ctx.fill();
    }
  }, [showHeatmap, apiReadings, selectedState, selectedCity, zoomLevel, viewTick, mapReady]);

  // Render zoom-dependent layer markers with screen-space collision detection
  useEffect(() => {
    const group = dynamicGroupRef.current;
    const map = mapInstance.current;
    if (!group || !map || !mapReady) return;

    const matchLocation = (itemState?: string | null, itemCity?: string | null) => {
      if (selectedState && (itemState ?? "").toLowerCase() !== selectedState.toLowerCase()) {
        return false;
      }
      if (selectedCity && (itemCity ?? "").toLowerCase() !== selectedCity.toLowerCase()) {
        return false;
      }
      return true;
    };

    import("leaflet").then((L) => {
      group.clearLayers();

      // 1. Live OpenWeatherMap District Layer (Temperature / Rainfall / Humidity / Wind)
      if (activeLayer !== "alerts") {
        const validApi = apiReadings
          .filter(
            (r): r is MapApiReadingItem & { latitude: number; longitude: number } =>
              r.latitude !== null &&
              r.longitude !== null &&
              matchLocation(r.state, r.city)
          )
          .sort((a, b) => {
            const ap = PRIORITY_CITIES.has(a.city ?? "") ? 0 : 1;
            const bp = PRIORITY_CITIES.has(b.city ?? "") ? 0 : 1;
            if (ap !== bp) return ap - bp;
            return (a.city ?? "").localeCompare(b.city ?? "");
          });

        const showCityLabel = zoomLevel >= 6.0 || Boolean(selectedState) || Boolean(selectedCity);
        const placedBoxes: { x1: number; y1: number; x2: number; y2: number }[] = [];
        const pad = 4;

        for (const r of validApi) {
          let metricVal = "";
          let pillColor = "#1d4ed8";
          let pillBorder = "#bfdbfe";

          if (activeLayer === "temperature") {
            if (typeof r.temperature !== "number") continue;
            metricVal = `${Math.round(r.temperature)}°`;
            pillColor = r.temperature >= 38 ? "#b91c1c" : r.temperature <= 10 ? "#0369a1" : "#1d4ed8";
          } else if (activeLayer === "rainfall") {
            const rain = typeof r.rain_1h === "number" ? r.rain_1h : 0;
            metricVal = `${rain.toFixed(1)}mm`;
            pillColor = rain > 0 ? "#0284c7" : "#64748b";
            pillBorder = rain > 0 ? "#7dd3fc" : "#cbd5e1";
          } else if (activeLayer === "humidity") {
            if (typeof r.humidity !== "number") continue;
            metricVal = `${Math.round(r.humidity)}%`;
            pillColor = "#0f766e";
            pillBorder = "#99f6e4";
          } else if (activeLayer === "wind") {
            if (typeof r.wind_speed !== "number") continue;
            metricVal = `${Math.round(r.wind_speed)}km/h`;
            pillColor = "#4338ca";
            pillBorder = "#c7d2fe";
          }

          const pt = map.latLngToContainerPoint([r.latitude, r.longitude]);
          const pillText = showCityLabel && r.city ? `${r.city} ${metricVal}` : metricVal;
          const boxW = Math.max(36, pillText.length * 6.3 + 10);
          const boxH = 18;
          const candidate = {
            x1: pt.x - boxW / 2 - pad,
            y1: pt.y - boxH - pad,
            x2: pt.x + boxW / 2 + pad,
            y2: pt.y + pad,
          };

          const collides = placedBoxes.some(
            (b) => !(candidate.x2 < b.x1 || candidate.x1 > b.x2 || candidate.y2 < b.y1 || candidate.y1 > b.y2)
          );
          if (collides && !selectedCity) continue;
          placedBoxes.push(candidate);

          const marker = L.marker([r.latitude, r.longitude], {
            icon: L.divIcon({
              className: "",
              iconSize: [boxW, boxH],
              iconAnchor: [boxW / 2, boxH],
              html: `<span style="display:inline-block;font-family:var(--font-mono),monospace;font-size:10px;font-weight:600;color:${pillColor};background:rgba(255,255,255,0.95);border:1px solid ${pillBorder};border-radius:4px;padding:1px 4px;white-space:nowrap;box-shadow:0 1px 2px rgba(15,23,42,0.08);">${escapeHtml(pillText)}</span>`,
            }),
          }).addTo(group);

          marker.bindPopup(
            `<div style="font-family:var(--font-sans),sans-serif;font-size:12px;min-width:185px;">
              <div style="font-size:10px;font-weight:600;text-transform:uppercase;color:#1d4ed8;">OpenWeatherMap · Live API</div>
              <div style="font-weight:600;margin:2px 0;">${escapeHtml(r.city ?? "—")}, ${escapeHtml(r.state ?? "—")}</div>
              <div style="font-family:var(--font-mono),monospace;font-size:11px;line-height:1.5;">
                Temp: ${r.temperature != null ? r.temperature.toFixed(1) : "—"}°C · Hum: ${r.humidity ?? "—"}%<br/>
                Wind: ${r.wind_speed != null ? r.wind_speed.toFixed(1) : "—"} km/h · Rain: ${(r.rain_1h ?? 0).toFixed(1)} mm
              </div>
            </div>`
          );
        }
      }

      // 2. IoT & Simulated Stations
      for (const st of stations) {
        if (st.latitude === null || st.longitude === null) continue;
        if (!matchLocation(st.state, st.city)) continue;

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
          `<div style="font-family:var(--font-sans),sans-serif;font-size:12px;min-width:165px;">
            <div style="font-size:10px;font-weight:600;text-transform:uppercase;color:${st.is_simulated ? "#64748b" : "#1d4ed8"};">
              Station ${escapeHtml(st.id)} · ${st.is_simulated ? "SIMULATED" : "LIVE HARDWARE IOT"}
            </div>
            <div style="font-weight:600;margin:2px 0;">${escapeHtml(st.city || st.name)}</div>
            <div style="font-size:11px;color:#475569;">${escapeHtml(st.state)} · ${escapeHtml(st.status)}</div>
          </div>`
        );
      }

      // 3. Weather Alerts / Active Events
      const visibleEvents = events.filter((e) => {
        if (selectedCategory && e.category !== selectedCategory) return false;
        return matchLocation(e.state, e.city);
      });

      for (const ev of visibleEvents) {
        if (ev.latitude == null || ev.longitude == null) continue;
        const color = ev.severity >= 4 ? "#dc2626" : ev.severity === 3 ? "#d97706" : "#1d4ed8";
        const sz = activeLayer === "alerts" ? 16 : 13;
        const marker = L.marker([ev.latitude, ev.longitude], {
          icon: L.divIcon({
            className: "",
            iconSize: [sz, sz],
            iconAnchor: [sz / 2, sz / 2],
            html: `<svg width="${sz}" height="${sz}" viewBox="0 0 14 14"><rect x="2" y="2" width="10" height="10" rx="2" fill="${color}" stroke="#ffffff" stroke-width="1.5"/></svg>`,
          }),
        }).addTo(group);

        marker.bindPopup(
          `<div style="font-family:var(--font-sans),sans-serif;font-size:12px;min-width:190px;">
            <div style="font-size:10px;font-weight:600;text-transform:uppercase;color:${color};">
              ${escapeHtml(ev.category)} · Severity ${ev.severity}/5
            </div>
            <div style="font-weight:600;margin:3px 0;">${escapeHtml(ev.title)}</div>
            <div style="font-family:var(--font-mono),monospace;font-size:11px;color:#64748b;">
              ${ev.latitude.toFixed(2)}°N, ${ev.longitude.toFixed(2)}°E · ${ev.report_count} reports
            </div>
            <a href="/events/${encodeURIComponent(ev.id)}" style="display:inline-block;margin-top:4px;font-size:12px;color:#1d4ed8;font-weight:500;">View details</a>
          </div>`
        );
      }
    });
  }, [
    events,
    stations,
    apiReadings,
    selectedCategory,
    selectedState,
    selectedCity,
    activeLayer,
    zoomLevel,
    viewTick,
    mapReady,
  ]);

  return (
    <div className="border border-slate-200 dark:border-slate-800 rounded-md bg-[#eef4f8] dark:bg-slate-900 overflow-hidden relative">
      <div ref={mapRef} className={`w-full ${heightClass}`} />
      <canvas
        ref={heatCanvasRef}
        className="pointer-events-none absolute inset-0 z-[450]"
        aria-hidden="true"
      />
      {showHeatmap && (
        <div className="absolute bottom-2.5 left-2.5 z-[1000] bg-white/95 dark:bg-slate-900/95 border border-slate-200 dark:border-slate-700 rounded px-2.5 py-1.5 shadow-sm">
          <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1">
            Temperature Scale (°C)
          </div>
          <div className="flex items-center gap-1.5">
            <span className="font-mono text-[10px] text-slate-600 dark:text-slate-300">0°</span>
            <div
              className="h-2 w-32 rounded-sm"
              style={{
                background:
                  "linear-gradient(90deg, #2563eb 0%, #06b6d4 33%, #eab308 56%, #f97316 78%, #dc2626 100%)",
              }}
            />
            <span className="font-mono text-[10px] text-slate-600 dark:text-slate-300">42°+</span>
          </div>
        </div>
      )}
    </div>
  );
}
