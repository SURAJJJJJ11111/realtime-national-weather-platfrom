"use client";
import { useEffect, useState } from "react";
import {
  Area,
  Bar,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { formatTimeIST } from "@/lib/bulletin";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export interface ForecastTargetLocation {
  id: string;
  name: string;
  city?: string | null;
  state?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  source_type: string;
  temperature_c: number;
  humidity_pct: number;
  pressure_hpa: number;
  wind_speed_kmh: number;
  precipitation_mm: number;
}

interface HazardProbs {
  heavy_rainfall: number;
  extreme_heat: number;
  extreme_cold: number;
  strong_winds: number;
}

interface HorizonEntry {
  horizon_label: string;
  offset_hours: number;
  timestamp: string;
  forecast_inputs: {
    temperature_c: number;
    humidity_pct: number;
    precip_1h_mm: number;
    precip_24h_mm: number;
    wind_speed_kmh: number;
    pressure_hpa: number;
  };
  projected_risk: {
    risk_level: string;
    risk_score: number;
    probabilities: Record<string, number>;
    basis: string;
  };
  calibrated_hazards: {
    horizon_days: number;
    window_label: string;
    probabilities: HazardProbs;
    basis: string;
  } | null;
}

interface HourlyPoint {
  offset_hours: number;
  timestamp: string;
  temperature_c: number;
  humidity_pct: number;
  precip_1h_mm: number;
  precip_24h_mm: number;
  wind_speed_kmh: number;
  projected_risk_level: string;
  projected_risk_score: number;
}

interface EscalationAlert {
  severity: string;
  title: string;
  expected_time?: string | null;
  from_level?: string;
  to_level?: string;
  explanation: string;
}

interface HazardDefinition {
  label: string;
  threshold: string;
  windows: string;
}

interface ForecastResponse {
  location: {
    name: string;
    city?: string | null;
    state?: string | null;
    latitude: number;
    longitude: number;
    source_type: string;
  };
  climatology: {
    matched_city?: string | null;
    is_verified_local?: boolean;
    baseline_source: string;
    mean_c: number | null;
    min_c?: number | null;
    max_c?: number | null;
  };
  current_classification: {
    risk_level: string;
    confidence: number;
    probabilities: Record<string, number>;
    model_version: string;
    explanation: string;
  };
  horizons: HorizonEntry[];
  calibrated_outlook?: {
    "24h": HazardProbs;
    "48h": HazardProbs;
    "72h": HazardProbs;
  };
  hazard_definitions?: Record<string, HazardDefinition>;
  hourly_series: HourlyPoint[];
  escalation_alerts: EscalationAlert[];
  narrative: string;
  forecast_provider: string;
  forecaster_version: string;
}

export interface HazardEvalMetrics {
  algorithm?: string;
  metrics?: Record<
    string,
    Record<
      string,
      {
        brier_score?: number;
        ece_10bin?: number;
        roc_auc?: number;
        pr_auc?: number;
        f1_at_0_5?: number;
      }
    >
  >;
}

const HAZARD_LABELS: { key: keyof HazardProbs; label: string; defaultThreshold: string }[] = [
  { key: "heavy_rainfall", label: "Heavy Rainfall", defaultThreshold: "Daily precip >= 25.0 mm" },
  { key: "extreme_heat", label: "Extreme Heat", defaultThreshold: "Daily max >= 40.0 °C or mean >= 35.0 °C" },
  { key: "extreme_cold", label: "Extreme Cold", defaultThreshold: "Daily min <= 8.0 °C or mean <= 12.0 °C" },
  { key: "strong_winds", label: "Strong Winds", defaultThreshold: "Daily mean 10m wind >= 22.0 km/h" },
];

function riskBadgeClass(level: string) {
  if (level === "high") {
    return "bg-red-50 text-red-700 border-red-200 dark:bg-red-950/50 dark:text-red-300 dark:border-red-800";
  }
  if (level === "moderate") {
    return "bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800";
  }
  return "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800";
}

function MetricTooltip({ label, tip }: { label: string; tip: string }) {
  return (
    <span
      title={tip}
      className="inline-flex items-center gap-1 px-2 py-0.5 rounded border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/70 text-[11px] text-slate-600 dark:text-slate-300 cursor-help"
    >
      <span>{label}</span>
      <span className="font-mono text-[10px] text-slate-400">ⓘ</span>
    </span>
  );
}

export default function FutureForecastPanel({
  target,
  hazardEval,
}: {
  target: ForecastTargetLocation | null;
  hazardEval?: HazardEvalMetrics | null;
}) {
  const [forecast, setForecast] = useState<ForecastResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!target || target.latitude == null || target.longitude == null) return;
    let cancelled = false;
    setLoading(true);
    setError(null);

    const params = new URLSearchParams({
      lat: String(target.latitude),
      lon: String(target.longitude),
      name: target.name,
      source_type: target.source_type,
      temp: String(target.temperature_c),
      humidity: String(target.humidity_pct),
      precip: String(target.precipitation_mm),
      wind: String(target.wind_speed_kmh),
      pressure: String(target.pressure_hpa),
    });
    if (target.city) params.set("city", target.city);
    if (target.state) params.set("state", target.state);

    fetch(`${API_BASE}/api/v1/ai/forecast-risk?${params.toString()}`)
      .then(async (r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return (await r.json()) as ForecastResponse;
      })
      .then((json) => {
        if (!cancelled) setForecast(json);
      })
      .catch(() => {
        if (!cancelled) setError("Unable to load Open-Meteo 72h forecast for this location.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [target]);

  if (!target) return null;

  const chartData = (forecast?.hourly_series ?? []).map((p) => ({
    label: `+${p.offset_hours}h`,
    offset: p.offset_hours,
    ist: formatTimeIST(p.timestamp),
    riskScore: p.projected_risk_score,
    temp: p.temperature_c,
    rain24h: p.precip_24h_mm,
    riskLevel: p.projected_risk_level,
  }));

  return (
    <section
      aria-label="72-Hour Future Weather Hazard Forecast"
      className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md p-4 sm:p-6 space-y-5"
    >
      {/* Header + Metric Glossary Tooltips */}
      <div className="flex flex-col gap-3 pb-3 border-b border-slate-200 dark:border-slate-800">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2 text-xs font-mono uppercase tracking-wider text-slate-500 dark:text-slate-400">
              <span>Open-Meteo 72h Hourly Forecast</span>
              <span>·</span>
              <span>{forecast?.forecaster_version ?? "hazard-cal-v1"}</span>
            </div>
            <h2 className="text-lg font-semibold text-slate-900 dark:text-white mt-0.5">
              Future Hazard Forecasting — {target.name}
              {target.state ? `, ${target.state}` : ""} ({target.source_type})
            </h2>
          </div>

          {forecast && (
            <div className="flex flex-wrap items-center gap-2">
              <span
                title="Current-condition risk tier classified by risk-gb-v1 on the latest live reading."
                className={`px-2.5 py-1 text-xs font-mono font-semibold uppercase rounded border ${riskBadgeClass(
                  forecast.current_classification.risk_level
                )}`}
              >
                Current Risk: {forecast.current_classification.risk_level}
              </span>
              <span
                title="Snapshot classifier confidence: max(predict_proba) on current weather inputs. Not a future disaster probability."
                className="px-2.5 py-1 text-xs font-mono rounded border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-700 dark:text-slate-200"
              >
                Classification Confidence: {Math.round(forecast.current_classification.confidence * 100)}%
              </span>
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <MetricTooltip
            label="Risk Level"
            tip="Discrete synoptic tier (Low / Moderate / High) from risk-gb-v1 based on temperature, humidity, precipitation, wind, and pressure."
          />
          <MetricTooltip
            label="Model Confidence"
            tip="Classifier certainty (0–100%) on the current weather snapshot. Does NOT represent historical accuracy or future event probability."
          />
          <MetricTooltip
            label="Projected Risk Score"
            tip="0–100 index (100×P(High) + 50×P(Moderate)) computed by running snapshot classifier risk-gb-v1 on Open-Meteo hourly forecast values."
          />
          <MetricTooltip
            label="Future Hazard Probability"
            tip="Calibrated probability (0–100%) from hazard-cal-v1 predicting whether a specific threshold event will occur on Day +1 (24h), Day +2 (48h), or Day +3 (72h)."
          />
        </div>
      </div>

      {loading && (
        <div className="py-6 text-sm text-slate-500 dark:text-slate-400">
          Fetching Open-Meteo 72h hourly forecast &amp; running calibrated hazard models...
        </div>
      )}

      {error && (
        <div className="p-3 rounded border border-red-200 bg-red-50 text-red-700 text-xs dark:border-red-900 dark:bg-red-950/40 dark:text-red-300">
          {error}
        </div>
      )}

      {forecast && !loading && (
        <>
          {/* Narrative + Historical Climatology Comparison */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            <div className="lg:col-span-2 p-3.5 rounded-md border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950/50 space-y-1.5">
              <div className="text-xs font-mono uppercase text-slate-500 dark:text-slate-400">
                72-Hour Forecast Summary &amp; Current Assessment
              </div>
              <p className="text-sm text-slate-800 dark:text-slate-200">{forecast.narrative}</p>
              <p className="text-xs text-slate-600 dark:text-slate-400">
                <strong className="font-medium">Current condition:</strong>{" "}
                {forecast.current_classification.explanation}
              </p>
            </div>

            <div className="p-3.5 rounded-md border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950/50 space-y-1.5">
              <div className="text-xs font-mono uppercase text-slate-500 dark:text-slate-400">
                Location Historical DOY Baseline
              </div>
              {forecast.climatology.is_verified_local && forecast.climatology.mean_c != null ? (
                <>
                  <div className="text-lg font-mono font-semibold text-slate-900 dark:text-white">
                    {forecast.climatology.mean_c.toFixed(1)} °C
                    <span className="ml-2 text-xs font-normal text-slate-500">
                      (Δ {target.temperature_c - forecast.climatology.mean_c >= 0 ? "+" : ""}
                      {(target.temperature_c - forecast.climatology.mean_c).toFixed(1)} °C now)
                    </span>
                  </div>
                  <div className="text-[11px] text-slate-500 dark:text-slate-400">
                    {forecast.climatology.baseline_source}
                    {forecast.climatology.min_c != null && forecast.climatology.max_c != null && (
                      <span>
                        {" "}
                        · Historical Range: {forecast.climatology.min_c}°C to {forecast.climatology.max_c}°C
                      </span>
                    )}
                  </div>
                </>
              ) : (
                <>
                  <div className="text-sm font-mono font-medium text-amber-700 dark:text-amber-300">
                    Local DOY Baseline Unavailable
                  </div>
                  <div className="text-[11px] text-slate-500 dark:text-slate-400">
                    {forecast.climatology.baseline_source}. Snapshot risk model uses its fixed 25.5 °C training reference.
                  </div>
                </>
              )}
            </div>
          </div>

          {/* Escalation & Hazard Alerts */}
          {forecast.escalation_alerts.length > 0 && (
            <div className="space-y-2">
              <div className="text-xs font-mono uppercase text-slate-500 dark:text-slate-400">
                Expected Occurrence &amp; Escalation Signals
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                {forecast.escalation_alerts.map((al, idx) => (
                  <div
                    key={idx}
                    className={`p-3 rounded-md border text-xs ${
                      al.severity === "warning"
                        ? "border-red-200 bg-red-50/70 text-red-900 dark:border-red-900/60 dark:bg-red-950/30 dark:text-red-200"
                        : "border-amber-200 bg-amber-50/70 text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/30 dark:text-amber-200"
                    }`}
                  >
                    <div className="flex items-center justify-between font-semibold">
                      <span>{al.title}</span>
                      {al.expected_time && (
                        <span className="font-mono text-[11px]">
                          {formatTimeIST(al.expected_time)} IST
                        </span>
                      )}
                    </div>
                    <p className="mt-1 opacity-90">{al.explanation}</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* 6h / 12h / 24h / 48h / 72h Hourly Forecast Projections */}
          <div>
            <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
              <span className="text-xs font-mono uppercase text-slate-500 dark:text-slate-400">
                Open-Meteo Forecast &amp; Projected Risk (6h – 72h)
              </span>
              <span className="text-[11px] text-slate-500 dark:text-slate-400">
                Projected Risk Score (0–100) = risk-gb-v1 evaluated on hourly forecast inputs
              </span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
              {forecast.horizons.map((hz) => (
                <div
                  key={hz.horizon_label}
                  className="p-3 rounded-md border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950/40 space-y-2"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-sm font-semibold text-slate-900 dark:text-white">
                      {hz.horizon_label}
                    </span>
                    <span
                      className={`px-2 py-0.5 text-[10px] font-mono font-semibold uppercase rounded border ${riskBadgeClass(
                        hz.projected_risk.risk_level
                      )}`}
                    >
                      {hz.projected_risk.risk_level} Risk
                    </span>
                  </div>

                  <div className="text-[11px] font-mono text-slate-700 dark:text-slate-200">
                    Projected Score: <strong>{hz.projected_risk.risk_score.toFixed(1)}</strong> / 100
                  </div>

                  <div className="text-[11px] font-mono text-slate-600 dark:text-slate-300 space-y-0.5">
                    <div>
                      {hz.forecast_inputs.temperature_c}°C · {hz.forecast_inputs.humidity_pct}% RH
                    </div>
                    <div>
                      Rain 24h: {hz.forecast_inputs.precip_24h_mm} mm · Wind:{" "}
                      {hz.forecast_inputs.wind_speed_kmh} km/h
                    </div>
                  </div>

                  <div className="pt-2 border-t border-slate-100 dark:border-slate-800">
                    {hz.calibrated_hazards ? (
                      <div className="space-y-1">
                        <div className="text-[10px] font-mono uppercase text-slate-400">
                          Calibrated Hazard Prob ({hz.calibrated_hazards.window_label})
                        </div>
                        {HAZARD_LABELS.map((hl) => {
                          const pct = Math.round(
                            (hz.calibrated_hazards?.probabilities[hl.key] ?? 0) * 100
                          );
                          return (
                            <div key={hl.key} className="flex items-center justify-between text-[11px]">
                              <span className="text-slate-600 dark:text-slate-300">{hl.label}</span>
                              <span
                                className={`font-mono font-medium ${
                                  pct >= 50
                                    ? "text-red-600 dark:text-red-400"
                                    : pct >= 20
                                    ? "text-amber-600 dark:text-amber-400"
                                    : "text-slate-500 dark:text-slate-400"
                                }`}
                              >
                                {pct}%
                              </span>
                            </div>
                          );
                        })}
                      </div>
                    ) : (
                      <div className="text-[11px] text-slate-400 dark:text-slate-500">
                        Sub-daily forecast projection only. Calibrated daily hazard probabilities apply to +24h, +48h, and +72h.
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Dedicated Calibrated Hazard Definitions & 24h-72h Outlook */}
          {forecast.calibrated_outlook && (
            <div className="p-3.5 rounded-md border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-950/40 space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-mono uppercase text-slate-500 dark:text-slate-400">
                  Calibrated Future Hazard Probabilities — Event Definitions &amp; Daily Windows
                </span>
                <span className="text-[11px] font-mono text-slate-500 dark:text-slate-400">
                  Sigmoid-calibrated on 2021–2022 · Verified on 2023–2024
                </span>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                {HAZARD_LABELS.map((hl) => {
                  const defn = forecast.hazard_definitions?.[hl.key];
                  const p24 = Math.round((forecast.calibrated_outlook?.["24h"]?.[hl.key] ?? 0) * 100);
                  const p48 = Math.round((forecast.calibrated_outlook?.["48h"]?.[hl.key] ?? 0) * 100);
                  const p72 = Math.round((forecast.calibrated_outlook?.["72h"]?.[hl.key] ?? 0) * 100);
                  return (
                    <div
                      key={hl.key}
                      className="p-2.5 rounded bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-1"
                    >
                      <div className="font-semibold text-slate-900 dark:text-white">{hl.label}</div>
                      <div className="text-[11px] text-slate-500 dark:text-slate-400">
                        Threshold: {defn?.threshold ?? hl.defaultThreshold}
                      </div>
                      <div className="pt-1 font-mono text-[11px] text-slate-700 dark:text-slate-200 flex items-center justify-between">
                        <span>+24h: {p24}%</span>
                        <span>+48h: {p48}%</span>
                        <span>+72h: {p72}%</span>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Interactive 72h Future Risk Trend Chart */}
          <div className="p-4 rounded-md border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-950/30">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-1 mb-3">
              <div>
                <h3 className="text-sm font-semibold text-slate-900 dark:text-white">
                  72-Hour Projected Risk &amp; Weather Trend
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Hourly projected risk score (0–100) alongside Open-Meteo forecast temperature (°C) and 24h rolling rainfall (mm)
                </p>
              </div>
            </div>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={chartData} margin={{ top: 8, right: 16, left: 0, bottom: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" opacity={0.2} />
                  <XAxis dataKey="label" interval={5} tick={{ fontSize: 11 }} />
                  <YAxis yAxisId="left" domain={[0, 100]} tick={{ fontSize: 11 }} />
                  <YAxis yAxisId="right" orientation="right" tick={{ fontSize: 11 }} />
                  <Tooltip labelFormatter={(lbl) => `Forecast Horizon ${String(lbl)}`} />
                  <Area
                    yAxisId="left"
                    type="monotone"
                    dataKey="riskScore"
                    name="Projected Risk Score (0-100)"
                    stroke="#dc2626"
                    fill="#dc2626"
                    fillOpacity={0.14}
                    strokeWidth={2}
                  />
                  <Line
                    yAxisId="right"
                    type="monotone"
                    dataKey="temp"
                    name="Forecast Temp (°C)"
                    stroke="#1d4ed8"
                    dot={false}
                    strokeWidth={2}
                  />
                  <Bar
                    yAxisId="right"
                    dataKey="rain24h"
                    name="24h Rain (mm)"
                    fill="#0891b2"
                    opacity={0.45}
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Calibrated Forecaster Validation Table */}
          {hazardEval?.metrics && (
            <div className="p-3.5 rounded-md border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950/40">
              <div className="text-xs font-mono uppercase text-slate-500 dark:text-slate-400 mb-2">
                Calibrated Forecaster Verification (Held-Out 2023–2024 Test Set · {hazardEval.algorithm})
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                {HAZARD_LABELS.map((hl) => {
                  const m24 = hazardEval.metrics?.[hl.key]?.["24h"];
                  const m72 = hazardEval.metrics?.[hl.key]?.["72h"];
                  return (
                    <div
                      key={hl.key}
                      className="p-2.5 rounded bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-0.5"
                    >
                      <div className="font-semibold text-slate-900 dark:text-white">{hl.label}</div>
                      <div className="font-mono text-[11px] text-slate-600 dark:text-slate-300">
                        +24h AUC: {m24?.roc_auc?.toFixed(3) ?? "—"} · Brier: {m24?.brier_score?.toFixed(4) ?? "—"} · ECE: {m24?.ece_10bin?.toFixed(4) ?? "—"}
                      </div>
                      <div className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                        +72h AUC: {m72?.roc_auc?.toFixed(3) ?? "—"} · Brier: {m72?.brier_score?.toFixed(4) ?? "—"} · ECE: {m72?.ece_10bin?.toFixed(4) ?? "—"}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </>
      )}
    </section>
  );
}
