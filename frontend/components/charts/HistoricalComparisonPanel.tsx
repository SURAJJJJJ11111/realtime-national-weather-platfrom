"use client";
import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { HistoricalComparisonResponse } from "@/types";
import { formatTimeIST } from "@/lib/bulletin";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const YEARS = [2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024];

type ViewMode = "monthly" | "annual";
type MetricTab = "temperature" | "humidity" | "rainfall";

export default function HistoricalComparisonPanel() {
  const [city, setCity] = useState<string>("Delhi");
  const [selectedYear, setSelectedYear] = useState<number | "all">("all");
  const [viewMode, setViewMode] = useState<ViewMode>("monthly");
  const [metricTab, setMetricTab] = useState<MetricTab>("temperature");
  const [data, setData] = useState<HistoricalComparisonResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    const params = new URLSearchParams({ city });
    if (viewMode === "monthly" && selectedYear !== "all") {
      params.set("year", String(selectedYear));
    }
    fetch(`${API_BASE}/api/v1/weather/historical-comparison?${params.toString()}`)
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json() as Promise<HistoricalComparisonResponse>;
      })
      .then((json) => {
        if (active) setData(json);
      })
      .catch(() => {
        if (active) setError("Unable to load historical NASA POWER / Open-Meteo comparison.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [city, selectedYear, viewMode]);

  const nasaMeta = data?.sources?.nasa_power;
  const omMeta = data?.sources?.open_meteo;
  const cityMetrics = data?.cross_source_metrics?.city;

  const chartData =
    viewMode === "annual"
      ? (data?.annual_comparison ?? []).map((pt) => ({
          label: String(pt.year),
          openMeteo:
            metricTab === "temperature"
              ? pt.om_temp_mean_c
              : metricTab === "humidity"
              ? pt.om_humidity_pct
              : pt.om_precipitation_mm,
          nasaPower:
            metricTab === "temperature"
              ? pt.nasa_temp_mean_c
              : metricTab === "humidity"
              ? pt.nasa_humidity_pct
              : pt.nasa_precipitation_mm,
        }))
      : (data?.monthly_comparison ?? []).map((pt) => ({
          label: pt.month_label,
          openMeteo:
            metricTab === "temperature"
              ? pt.om_temp_mean_c
              : metricTab === "humidity"
              ? pt.om_humidity_pct
              : pt.om_precipitation_mm,
          nasaPower:
            metricTab === "temperature"
              ? pt.nasa_temp_mean_c
              : metricTab === "humidity"
              ? pt.nasa_humidity_pct
              : pt.nasa_precipitation_mm,
        }));

  const unitLabel =
    metricTab === "temperature" ? "°C" : metricTab === "humidity" ? "%" : "mm/day";

  return (
    <section
      aria-label="Historical weather comparison"
      className="mt-8 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md p-4 sm:p-6 space-y-5"
    >
      {/* Header + Clear Historical vs Live Distinction */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 border-b border-slate-200 dark:border-slate-800 pb-4">
        <div>
          <div className="flex flex-wrap items-center gap-2 mb-1">
            <span className="inline-flex items-center px-2 py-0.5 text-[11px] font-medium rounded-md border border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-300">
              Historical Reference (2015–2024) · Not Live Telemetry
            </span>
            <span className="text-xs text-slate-500 dark:text-slate-400">
              Gridded Reanalysis / Satellite Archive
            </span>
          </div>
          <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
            NASA POWER vs Open-Meteo Historical Comparison
          </h2>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Used for cross-source climatology verification. Live readings come separately from OpenWeatherMap and IoT stations.
          </p>
        </div>

        {/* Controls */}
        <div className="flex flex-wrap items-center gap-2">
          <label className="text-xs text-slate-600 dark:text-slate-300 flex items-center gap-1.5">
            <span>City</span>
            <select
              value={city}
              onChange={(e) => setCity(e.target.value)}
              className="px-2.5 py-1.5 text-xs rounded-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100"
            >
              {(data?.cities?.length ? data.cities : ["Delhi", "Mumbai", "Chennai", "Kolkata", "Bangalore"]).map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </label>

          <div className="inline-flex rounded-md border border-slate-200 dark:border-slate-700 p-0.5 bg-slate-50 dark:bg-slate-800">
            <button
              type="button"
              onClick={() => setViewMode("monthly")}
              className={`px-2.5 py-1 text-xs font-medium rounded ${
                viewMode === "monthly"
                  ? "bg-[#1d4ed8] text-white"
                  : "text-slate-600 dark:text-slate-300"
              }`}
            >
              Monthly
            </button>
            <button
              type="button"
              onClick={() => setViewMode("annual")}
              className={`px-2.5 py-1 text-xs font-medium rounded ${
                viewMode === "annual"
                  ? "bg-[#1d4ed8] text-white"
                  : "text-slate-600 dark:text-slate-300"
              }`}
            >
              Annual Trend
            </button>
          </div>

          {viewMode === "monthly" && (
            <select
              aria-label="Filter year"
              value={selectedYear === "all" ? "all" : String(selectedYear)}
              onChange={(e) =>
                setSelectedYear(e.target.value === "all" ? "all" : Number(e.target.value))
              }
              className="px-2.5 py-1.5 text-xs rounded-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100"
            >
              <option value="all">2015–2024 Mean</option>
              {YEARS.map((y) => (
                <option key={y} value={String(y)}>
                  {y}
                </option>
              ))}
            </select>
          )}
        </div>
      </div>

      {/* Source Availability & Provenance Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <div className="p-3 rounded-md border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/40">
          <div className="flex items-center justify-between mb-1">
            <span className="text-xs font-semibold text-slate-900 dark:text-white">
              {nasaMeta?.name ?? "NASA POWER Daily"}
            </span>
            <span
              className={`px-1.5 py-0.5 text-[10px] font-medium rounded ${
                nasaMeta?.available
                  ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                  : "bg-slate-200 text-slate-600 dark:bg-slate-700 dark:text-slate-300"
              }`}
            >
              {nasaMeta?.available ? "Available" : "Unavailable"}
            </span>
          </div>
          <p className="text-[11px] text-slate-500 dark:text-slate-400">
            Period: {nasaMeta?.period ?? "2015–2024"} · Records:{" "}
            <span className="font-mono">{nasaMeta?.record_count?.toLocaleString() ?? "—"}</span>
          </p>
          <p className="text-[11px] text-slate-500 dark:text-slate-400">
            Collected:{" "}
            <span className="font-mono">
              {nasaMeta?.collected_at ? `${formatTimeIST(nasaMeta.collected_at)} IST` : "—"}
            </span>
          </p>
        </div>

        <div className="p-3 rounded-md border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/40">
          <div className="flex items-center justify-between mb-1">
            <span className="text-xs font-semibold text-slate-900 dark:text-white">
              {omMeta?.name ?? "Open-Meteo Archive"}
            </span>
            <span
              className={`px-1.5 py-0.5 text-[10px] font-medium rounded ${
                omMeta?.available
                  ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                  : "bg-slate-200 text-slate-600 dark:bg-slate-700 dark:text-slate-300"
              }`}
            >
              {omMeta?.available ? "Available" : "Unavailable"}
            </span>
          </div>
          <p className="text-[11px] text-slate-500 dark:text-slate-400">
            Period: {omMeta?.period ?? "2015–2024"} · Records:{" "}
            <span className="font-mono">{omMeta?.record_count?.toLocaleString() ?? "—"}</span>
          </p>
          <p className="text-[11px] text-slate-500 dark:text-slate-400">
            Collected:{" "}
            <span className="font-mono">
              {omMeta?.collected_at ? `${formatTimeIST(omMeta.collected_at)} IST` : "—"}
            </span>
          </p>
        </div>

        <div className="p-3 rounded-md border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/40">
          <div className="text-xs font-semibold text-slate-900 dark:text-white mb-1">
            {city} Cross-Source Agreement
          </div>
          <p className="text-[11px] text-slate-500 dark:text-slate-400">
            Temp r:{" "}
            <span className="font-mono text-slate-800 dark:text-slate-200">
              {cityMetrics?.temp_pearson_r?.toFixed(3) ?? "—"}
            </span>{" "}
            · MAE:{" "}
            <span className="font-mono text-slate-800 dark:text-slate-200">
              {cityMetrics?.temp_mae_c != null ? `${cityMetrics.temp_mae_c.toFixed(2)} °C` : "—"}
            </span>
          </p>
          <p className="text-[11px] text-slate-500 dark:text-slate-400">
            Humidity r:{" "}
            <span className="font-mono text-slate-800 dark:text-slate-200">
              {cityMetrics?.humidity_pearson_r?.toFixed(3) ?? "—"}
            </span>{" "}
            · Precip r:{" "}
            <span className="font-mono text-slate-800 dark:text-slate-200">
              {cityMetrics?.precip_pearson_r?.toFixed(3) ?? "—"}
            </span>
          </p>
        </div>
      </div>

      {/* Variable Selector */}
      <div className="flex flex-wrap items-center gap-2">
        {(
          [
            { id: "temperature", label: "Temperature (°C)" },
            { id: "humidity", label: "Relative Humidity (%)" },
            { id: "rainfall", label: "Precipitation (mm/day)" },
          ] as const
        ).map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setMetricTab(tab.id)}
            className={`px-3 py-1.5 text-xs font-medium rounded-md border transition-colors ${
              metricTab === tab.id
                ? "border-[#1d4ed8] bg-[#1d4ed8] text-white"
                : "border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Chart Area */}
      {loading ? (
        <div className="h-64 rounded bg-slate-100 dark:bg-slate-800 animate-pulse" />
      ) : error ? (
        <p role="alert" className="text-sm text-red-600 dark:text-red-400 py-6">
          {error}
        </p>
      ) : !data?.available || chartData.length === 0 ? (
        <p className="text-sm text-slate-500 dark:text-slate-400 py-6">
          {data?.message ?? "No historical comparison records available yet."}
        </p>
      ) : (
        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            {metricTab === "rainfall" ? (
              <BarChart data={chartData} margin={{ top: 8, right: 16, left: 0, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#cbd5e1" opacity={0.4} />
                <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} unit={` ${unitLabel}`} width={68} />
                <Tooltip />
                <Legend />
                <Bar dataKey="openMeteo" name="Open-Meteo (mm/day)" fill="#1d4ed8" radius={[2, 2, 0, 0]} />
                <Bar dataKey="nasaPower" name="NASA POWER (mm/day)" fill="#d97706" radius={[2, 2, 0, 0]} />
              </BarChart>
            ) : (
              <LineChart data={chartData} margin={{ top: 8, right: 16, left: 0, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#cbd5e1" opacity={0.4} />
                <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} unit={` ${unitLabel}`} width={62} />
                <Tooltip />
                <Legend />
                <Line
                  type="monotone"
                  dataKey="openMeteo"
                  name={`Open-Meteo (${unitLabel})`}
                  stroke="#1d4ed8"
                  strokeWidth={2}
                  dot={{ r: 3 }}
                />
                <Line
                  type="monotone"
                  dataKey="nasaPower"
                  name={`NASA POWER (${unitLabel})`}
                  stroke="#d97706"
                  strokeWidth={2}
                  strokeDasharray="5 3"
                  dot={{ r: 3 }}
                />
              </LineChart>
            )}
          </ResponsiveContainer>
        </div>
      )}
    </section>
  );
}
