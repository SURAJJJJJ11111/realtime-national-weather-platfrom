"use client";
import { useState, useEffect, useRef } from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { CloudRain, Filter, X, Layers, RefreshCw } from "lucide-react";

// Leaflet must be loaded client-side only (uses `window`)
const MapContent = dynamic(() => import("@/components/map/MapContent"), { ssr: false });

const CATEGORIES = ["Rainfall", "Thunderstorm", "Flood", "Heatwave", "Fog", "DustStorm", "StrongWind"];
const STATES = [
  "Andhra Pradesh","Assam","Bihar","Chhattisgarh","Delhi","Goa","Gujarat","Haryana",
  "Himachal Pradesh","Jharkhand","Karnataka","Kerala","Madhya Pradesh","Maharashtra",
  "Manipur","Meghalaya","Mizoram","Nagaland","Odisha","Punjab","Rajasthan","Sikkim",
  "Tamil Nadu","Telangana","Tripura","Uttar Pradesh","Uttarakhand","West Bengal",
];

export interface MapFilters {
  state: string; category: string; status: string; minSeverity: string;
}

export default function MapPage() {
  const [filters, setFilters] = useState<MapFilters>({ state: "", category: "", status: "accepted", minSeverity: "" });
  const [showFilters, setShowFilters] = useState(false);
  const [eventCount, setEventCount] = useState<number | null>(null);

  function updateFilter(key: keyof MapFilters, val: string) {
    setFilters(f => ({ ...f, [key]: val }));
  }
  function clearFilters() {
    setFilters({ state: "", category: "", status: "accepted", minSeverity: "" });
  }

  return (
    <div className="h-screen flex flex-col bg-slate-950">
      {/* Top bar */}
      <div className="flex items-center justify-between px-4 py-2.5 bg-slate-900 border-b border-slate-800 shrink-0 z-20">
        <div className="flex items-center gap-4">
          <Link href="/" className="flex items-center gap-2 text-slate-300 hover:text-white text-sm font-medium">
            <CloudRain className="w-4 h-4 text-blue-400" /> NWIP
          </Link>
          <span className="text-slate-600">|</span>
          <span className="text-sm font-semibold text-white">India Weather Map</span>
          {eventCount !== null && (
            <span className="text-xs text-slate-400 bg-slate-800 px-2 py-0.5 rounded-full">
              {eventCount} event{eventCount !== 1 ? "s" : ""} shown
            </span>
          )}
        </div>
        <div className="flex items-center gap-2">
          <Link href="/dashboard" className="text-xs text-slate-400 hover:text-slate-200 px-2">Dashboard</Link>
          <Link href="/analytics" className="text-xs text-slate-400 hover:text-slate-200 px-2">Analytics</Link>
          <Link href="/report" className="text-xs bg-blue-600 hover:bg-blue-700 text-white px-3 py-1.5 rounded-lg">Report Event</Link>
          <button
            onClick={() => setShowFilters(f => !f)}
            className={`flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-lg border transition-colors ${showFilters ? "bg-blue-600 border-blue-500 text-white" : "bg-slate-800 border-slate-700 text-slate-300 hover:bg-slate-700"}`}
          >
            <Filter className="w-3.5 h-3.5" /> Filters
          </button>
        </div>
      </div>

      {/* Filter panel */}
      {showFilters && (
        <div className="bg-slate-900 border-b border-slate-800 px-4 py-3 flex flex-wrap gap-3 items-center shrink-0 z-20">
          <select value={filters.state} onChange={e => updateFilter("state", e.target.value)}
            className="bg-slate-800 border border-slate-700 text-slate-300 text-xs rounded-lg px-3 py-1.5 focus:outline-none focus:border-blue-500">
            <option value="">All States</option>
            {STATES.map(s => <option key={s} value={s}>{s}</option>)}
          </select>
          <select value={filters.category} onChange={e => updateFilter("category", e.target.value)}
            className="bg-slate-800 border border-slate-700 text-slate-300 text-xs rounded-lg px-3 py-1.5 focus:outline-none focus:border-blue-500">
            <option value="">All Categories</option>
            {CATEGORIES.map(c => <option key={c} value={c}>{c}</option>)}
          </select>
          <select value={filters.status} onChange={e => updateFilter("status", e.target.value)}
            className="bg-slate-800 border border-slate-700 text-slate-300 text-xs rounded-lg px-3 py-1.5 focus:outline-none focus:border-blue-500">
            <option value="">All Statuses</option>
            <option value="accepted">Verified</option>
            <option value="pending">Pending</option>
            <option value="flagged">Flagged</option>
          </select>
          <select value={filters.minSeverity} onChange={e => updateFilter("minSeverity", e.target.value)}
            className="bg-slate-800 border border-slate-700 text-slate-300 text-xs rounded-lg px-3 py-1.5 focus:outline-none focus:border-blue-500">
            <option value="">Any Severity</option>
            <option value="1">Low+</option><option value="2">Moderate+</option>
            <option value="3">High+</option><option value="4">Severe+</option><option value="5">Extreme only</option>
          </select>
          <button onClick={clearFilters} className="flex items-center gap-1 text-xs text-slate-400 hover:text-slate-200 px-2 py-1.5">
            <X className="w-3 h-3" /> Clear
          </button>
        </div>
      )}

      {/* Map (fills remaining height) */}
      <div className="flex-1 relative">
        <MapContent filters={filters} onEventCountChange={setEventCount} />
      </div>

      {/* Legend */}
      <div className="absolute bottom-6 left-4 z-[1000] bg-slate-900/95 border border-slate-700 rounded-xl p-3 pointer-events-none">
        <p className="text-xs font-semibold text-slate-300 mb-2 flex items-center gap-1.5"><Layers className="w-3 h-3" /> Event Categories</p>
        <div className="grid grid-cols-2 gap-x-4 gap-y-1">
          {[["🌧️","Rainfall","#3b82f6"],["⛈️","Thunderstorm","#7c3aed"],["🌊","Flood","#0891b2"],
            ["🌡️","Heatwave","#dc2626"],["🌫️","Fog","#64748b"],["🌪️","Dust Storm","#d97706"],["💨","Strong Wind","#0d9488"]
          ].map(([icon, name]) => (
            <div key={name as string} className="flex items-center gap-1.5">
              <span className="text-xs">{icon as string}</span>
              <span className="text-xs text-slate-400">{name as string}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
