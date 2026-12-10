"use client";
import React, { useEffect, useState } from "react";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

interface RiskResult {
  risk_level: "low" | "moderate" | "high" | string;
  confidence: number;
  probabilities: Record<string, number>;
  model_version: string;
  processed_at: string;
}

interface RiskPredictionCardProps {
  initialTemp?: number | null;
  initialHumidity?: number | null;
  initialPressure?: number | null;
  initialWind?: number | null;
  initialPrecip?: number | null;
  climatologyMean?: number | null;
  baselineSource?: string | null;
  stationName?: string;
}

export default function RiskPredictionCard({
  initialTemp,
  initialHumidity,
  initialPressure,
  initialWind,
  initialPrecip,
  climatologyMean,
  baselineSource,
  stationName,
}: RiskPredictionCardProps) {
  const [temp, setTemp] = useState<string>(initialTemp != null ? String(initialTemp) : "28");
  const [humidity, setHumidity] = useState<string>(initialHumidity != null ? String(initialHumidity) : "65");
  const [precip, setPrecip] = useState<string>(initialPrecip != null ? String(initialPrecip) : "0");
  const [wind, setWind] = useState<string>(initialWind != null ? String(initialWind) : "12");
  const [pressure, setPressure] = useState<string>(initialPressure != null ? String(initialPressure) : "1012");
  const [result, setResult] = useState<RiskResult | null>(null);
  const [loading, setLoading] = useState<boolean>(false);

  useEffect(() => {
    if (initialTemp != null) setTemp(initialTemp.toFixed(1));
    if (initialHumidity != null) setHumidity(initialHumidity.toFixed(1));
    if (initialPressure != null) setPressure(initialPressure.toFixed(1));
    if (initialWind != null) setWind(initialWind.toFixed(1));
    if (initialPrecip != null) setPrecip(initialPrecip.toFixed(1));
  }, [initialTemp, initialHumidity, initialPressure, initialWind, initialPrecip]);

  async function runPrediction(tVal = temp, hVal = humidity, pVal = precip, wVal = wind, presVal = pressure) {
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/v1/ai/predict-risk`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          temperature_c: Number(tVal) || 25,
          humidity_pct: Math.max(0, Math.min(100, Number(hVal) || 60)),
          precipitation_mm: Math.max(0, Number(pVal) || 0),
          wind_speed_kmh: Math.max(0, Number(wVal) || 10),
          surface_pressure_hpa: Math.max(500, Math.min(1100, Number(presVal) || 1013)),
          climatology_mean_c: climatologyMean ?? undefined,
        }),
      });
      if (res.ok) {
        const data = (await res.json()) as RiskResult;
        setResult(data);
      }
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    runPrediction(
      initialTemp != null ? String(initialTemp) : temp,
      initialHumidity != null ? String(initialHumidity) : humidity,
      initialPrecip != null ? String(initialPrecip) : precip,
      initialWind != null ? String(initialWind) : wind,
      initialPressure != null ? String(initialPressure) : pressure
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialTemp, initialHumidity, initialPressure, initialWind, initialPrecip]);

  const badgeCls =
    result?.risk_level === "high"
      ? "bg-red-50 text-red-700 border-red-200 dark:bg-red-950/50 dark:text-red-300 dark:border-red-800"
      : result?.risk_level === "moderate"
      ? "bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800"
      : "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800";

  return (
    <section
      aria-label="ML Weather Risk Prediction"
      className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md p-4 sm:p-6 space-y-4"
    >
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-3 border-b border-slate-200 dark:border-slate-800">
        <div>
          <span className="text-xs font-mono uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Current-Condition Classification Confidence · GradientBoostingClassifier ({result?.model_version ?? "risk-gb-v1"})
          </span>
          <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
            What-If &amp; Live Snapshot Classifier {stationName ? `— ${stationName}` : ""}
          </h2>
          {climatologyMean != null ? (
            <p className="text-xs font-mono text-slate-500 dark:text-slate-400 mt-0.5">
              Verified Local DOY Baseline: {climatologyMean.toFixed(1)} °C ({baselineSource ?? "Climatology"}) · ΔT{" "}
              {((Number(temp) || 0) - climatologyMean >= 0 ? "+" : "")}
              {((Number(temp) || 0) - climatologyMean).toFixed(1)} °C
            </p>
          ) : (
            <p className="text-xs font-mono text-slate-500 dark:text-slate-400 mt-0.5">
              No local 2015–2024 DOY baseline available (risk-gb-v1 uses its fixed 25.5 °C training reference).
            </p>
          )}
        </div>

        {result && (
          <div className="flex flex-wrap items-center gap-2">
            <span
              title="Predicted current-condition risk tier from risk-gb-v1."
              className={`inline-flex px-2.5 py-1 text-xs font-mono font-semibold uppercase rounded border ${badgeCls}`}
            >
              {result.risk_level} Risk
            </span>
            <span
              title="Snapshot classification confidence: max(predict_proba). Not a future disaster probability."
              className="inline-flex px-2.5 py-1 text-xs font-mono rounded border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-700 dark:text-slate-200"
            >
              Confidence: {Math.round(result.confidence * 100)}%
            </span>
          </div>
        )}
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-6 gap-3 items-end">
        <label className="text-xs text-slate-600 dark:text-slate-300 space-y-1">
          <span>Temp (°C)</span>
          <input
            type="number"
            step="0.1"
            value={temp}
            onChange={(e) => setTemp(e.target.value)}
            className="w-full px-2.5 py-1.5 text-xs font-mono rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
          />
        </label>
        <label className="text-xs text-slate-600 dark:text-slate-300 space-y-1">
          <span>Humidity (%)</span>
          <input
            type="number"
            step="1"
            value={humidity}
            onChange={(e) => setHumidity(e.target.value)}
            className="w-full px-2.5 py-1.5 text-xs font-mono rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
          />
        </label>
        <label className="text-xs text-slate-600 dark:text-slate-300 space-y-1">
          <span>Rain (mm/day)</span>
          <input
            type="number"
            step="0.5"
            value={precip}
            onChange={(e) => setPrecip(e.target.value)}
            className="w-full px-2.5 py-1.5 text-xs font-mono rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
          />
        </label>
        <label className="text-xs text-slate-600 dark:text-slate-300 space-y-1">
          <span>Wind (km/h)</span>
          <input
            type="number"
            step="1"
            value={wind}
            onChange={(e) => setWind(e.target.value)}
            className="w-full px-2.5 py-1.5 text-xs font-mono rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
          />
        </label>
        <label className="text-xs text-slate-600 dark:text-slate-300 space-y-1">
          <span>Pressure (hPa)</span>
          <input
            type="number"
            step="1"
            value={pressure}
            onChange={(e) => setPressure(e.target.value)}
            className="w-full px-2.5 py-1.5 text-xs font-mono rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
          />
        </label>
        <button
          type="button"
          onClick={() => runPrediction()}
          disabled={loading}
          className="px-3 py-1.5 text-xs font-medium rounded bg-[#1d4ed8] text-white hover:bg-blue-800 disabled:opacity-50"
        >
          {loading ? "Predicting..." : "Predict Risk"}
        </button>
      </div>

      {result && (
        <div className="flex flex-wrap items-center gap-4 pt-2 text-xs font-mono text-slate-600 dark:text-slate-300">
          <span>Probabilities:</span>
          <span>Low: {Math.round((result.probabilities.low ?? 0) * 100)}%</span>
          <span>Moderate: {Math.round((result.probabilities.moderate ?? 0) * 100)}%</span>
          <span>High: {Math.round((result.probabilities.high ?? 0) * 100)}%</span>
          <span className="ml-auto text-[11px] text-slate-400">
            Trained on 2015–2020 · Evaluated 2023–2024 (Acc 95.95%, F1 0.9152)
          </span>
        </div>
      )}
    </section>
  );
}
