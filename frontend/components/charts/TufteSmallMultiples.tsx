"use client";
import React from "react";

export interface SeriesPoint {
  label: string;
  value: number;
}

interface SmallMultiplePanelProps {
  title: string;
  unit: string;
  points: SeriesPoint[];
}

function SmallMultiplePanel({ title, unit, points }: SmallMultiplePanelProps) {
  const width = 760;
  const height = 104;
  const padL = 46;
  const padR = 54;
  const padT = 14;
  const padB = 18;

  if (points.length === 0) {
    return (
      <div className="py-3 border-b border-slate-200 dark:border-slate-800 flex justify-between items-baseline">
        <span className="text-xs font-medium uppercase tracking-wider text-slate-600 dark:text-slate-300">
          {title} ({unit})
        </span>
        <span className="font-mono text-xs text-slate-400">No observations —</span>
      </div>
    );
  }

  const values = points.map((p) => p.value);
  const minVal = Math.min(...values);
  const maxVal = Math.max(...values);
  const span = maxVal - minVal || 1;
  const innerW = width - padL - padR;
  const innerH = height - padT - padB;

  const coords = points.map((p, i) => {
    const x = padL + (points.length === 1 ? innerW / 2 : (i / (points.length - 1)) * innerW);
    const y = padT + innerH - ((p.value - minVal) / span) * innerH;
    return { x, y, ...p };
  });

  const polylinePts = coords.map((c) => `${c.x.toFixed(1)},${c.y.toFixed(1)}`).join(" ");
  const latest = coords[coords.length - 1];

  return (
    <div className="py-2.5 border-b border-slate-200 dark:border-slate-800">
      <div className="flex items-baseline justify-between mb-1">
        <span className="text-xs font-medium uppercase tracking-wider text-slate-600 dark:text-slate-300">
          {title} ({unit})
        </span>
        <span className="font-mono text-xs text-slate-500 dark:text-slate-400">
          min {minVal.toFixed(1)} · max {maxVal.toFixed(1)} · latest {latest.value.toFixed(1)} {unit}
        </span>
      </div>

      <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-auto block" role="img" aria-label={`${title} time series`}>
        <line x1={padL} y1={padT} x2={width - padR} y2={padT} stroke="#cbd5e1" strokeWidth="0.6" strokeDasharray="2 3" />
        <line x1={padL} y1={padT + innerH} x2={width - padR} y2={padT + innerH} stroke="#cbd5e1" strokeWidth="0.6" strokeDasharray="2 3" />
        <text x={padL - 6} y={padT + 4} textAnchor="end" fontSize="10" fontFamily="var(--font-mono)" fill="#64748b">
          {maxVal.toFixed(1)}
        </text>
        <text x={padL - 6} y={padT + innerH + 3} textAnchor="end" fontSize="10" fontFamily="var(--font-mono)" fill="#64748b">
          {minVal.toFixed(1)}
        </text>
        <polyline fill="none" stroke="#1d4ed8" strokeWidth="1.5" points={polylinePts} />
        <circle cx={latest.x} cy={latest.y} r="3" fill="#1d4ed8" />
        <text x={latest.x + 6} y={latest.y + 3} fontSize="10" fontFamily="var(--font-mono)" fill="#1d4ed8">
          {latest.value.toFixed(1)}
        </text>
      </svg>
    </div>
  );
}

interface TufteSmallMultiplesProps {
  temperature: SeriesPoint[];
  humidity: SeriesPoint[];
  pressure: SeriesPoint[];
  xStartLabel?: string;
  xEndLabel?: string;
}

export default function TufteSmallMultiples({
  temperature,
  humidity,
  pressure,
  xStartLabel,
  xEndLabel,
}: TufteSmallMultiplesProps) {
  return (
    <div>
      <SmallMultiplePanel title="Temperature" unit="°C" points={temperature} />
      <SmallMultiplePanel title="Relative Humidity" unit="%" points={humidity} />
      <SmallMultiplePanel title="Sea-Level Pressure" unit="hPa" points={pressure} />
      {(xStartLabel || xEndLabel) && (
        <div className="flex justify-between font-mono text-[11px] text-slate-400 pt-2">
          <span>{xStartLabel}</span>
          <span>Shared Time Axis (IST)</span>
          <span>{xEndLabel}</span>
        </div>
      )}
    </div>
  );
}
