"use client";
import React from "react";
import type { MapLayerType } from "@/components/map/MapContent";
import { formatTimeIST } from "@/lib/bulletin";

interface MapToolbarProps {
  states: string[];
  districts: string[];
  selectedState: string;
  selectedCity: string;
  activeLayer: MapLayerType;
  showHeatmap: boolean;
  lastUpdatedAt: string | null;
  districtCoverage?: { live: number; total: number };
  onStateChange: (state: string) => void;
  onCityChange: (city: string) => void;
  onLayerChange: (layer: MapLayerType) => void;
  onToggleHeatmap: () => void;
  onReset: () => void;
}

const LAYERS: { id: MapLayerType; label: string }[] = [
  { id: "temperature", label: "Temp" },
  { id: "rainfall", label: "Rain" },
  { id: "humidity", label: "Humidity" },
  { id: "wind", label: "Wind" },
  { id: "alerts", label: "Alerts" },
];

export default function MapToolbar({
  states,
  districts,
  selectedState,
  selectedCity,
  activeLayer,
  showHeatmap,
  lastUpdatedAt,
  districtCoverage,
  onStateChange,
  onCityChange,
  onLayerChange,
  onToggleHeatmap,
  onReset,
}: MapToolbarProps) {
  return (
    <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md p-2.5 flex flex-wrap items-center gap-2">
      <label className="text-xs text-slate-600 dark:text-slate-300 flex items-center gap-1.5">
        <span className="font-medium">State/UT</span>
        <select
          aria-label="Select state or UT"
          value={selectedState}
          onChange={(e) => {
            onStateChange(e.target.value);
            onCityChange("");
          }}
          className="px-2 py-1 text-xs rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100"
        >
          <option value="">All India ({states.length})</option>
          {states.map((st) => (
            <option key={st} value={st}>
              {st}
            </option>
          ))}
        </select>
      </label>

      <label className="text-xs text-slate-600 dark:text-slate-300 flex items-center gap-1.5">
        <span className="font-medium">District</span>
        <select
          aria-label="Select district"
          value={selectedCity}
          onChange={(e) => onCityChange(e.target.value)}
          className="px-2 py-1 text-xs rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100 max-w-[170px]"
        >
          <option value="">All Districts ({districts.length})</option>
          {districts.map((d) => (
            <option key={d} value={d}>
              {d}
            </option>
          ))}
        </select>
      </label>

      <div
        className="inline-flex rounded border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 p-0.5"
        role="group"
        aria-label="Weather map layer"
      >
        {LAYERS.map((l) => (
          <button
            key={l.id}
            type="button"
            onClick={() => onLayerChange(l.id)}
            className={`px-2 py-0.5 text-xs font-medium rounded transition-colors ${
              activeLayer === l.id
                ? "bg-[#1d4ed8] text-white"
                : "text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white"
            }`}
          >
            {l.label}
          </button>
        ))}
      </div>

      <button
        type="button"
        onClick={onToggleHeatmap}
        aria-pressed={showHeatmap}
        className={`px-2.5 py-1 text-xs font-medium rounded border transition-colors ${
          showHeatmap
            ? "border-amber-600 bg-amber-50 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-700"
            : "border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800"
        }`}
      >
        Heatmap
      </button>

      {(selectedState || selectedCity) && (
        <button
          type="button"
          onClick={onReset}
          className="px-2 py-1 text-xs font-medium text-[#1d4ed8] dark:text-blue-400 hover:underline"
        >
          Reset
        </button>
      )}

      <div className="ml-auto flex items-center gap-3 text-[11px] font-mono text-slate-500 dark:text-slate-400">
        {districtCoverage && (
          <span>
            {districtCoverage.live}/{districtCoverage.total} districts
          </span>
        )}
        <span>
          Updated: {lastUpdatedAt ? `${formatTimeIST(lastUpdatedAt)} IST` : "—"}
        </span>
      </div>
    </div>
  );
}
