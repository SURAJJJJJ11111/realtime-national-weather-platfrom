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
  const height = 110;
  const padL = 44;
  const padR = 54;
  const padT = 14;
  const padB = 18;

  if (points.length === 0) {
    return (
      <div className="py-4 border-b border-[var(--rule-muted)]">
        <div className="flex justify-between items-baseline">
          <span className="font-label">{title}</span>
          <span className="font-mono-tabular text-xs text-[var(--ink-2)]">No observations</span>
        </div>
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
  const minIdx = values.indexOf(minVal);
  const maxIdx = values.indexOf(maxVal);
  const latest = coords[coords.length - 1];

  return (
    <div className="py-2 border-b border-[var(--rule-muted)]">
      <div className="flex items-baseline justify-between mb-1">
        <span className="font-label text-[var(--ink)]">{title} ({unit})</span>
        <span className="font-mono-tabular text-xs text-[var(--ink-2)]">
          min {minVal.toFixed(1)} · max {maxVal.toFixed(1)} · latest {latest.value.toFixed(1)} {unit}
        </span>
      </div>

      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="w-full h-auto block"
        role="img"
        aria-label={`${title} time series`}
      >
        {/* Light dotted horizontal reference lines */}
        <line x1={padL} y1={padT} x2={width - padR} y2={padT} stroke="var(--rule-muted)" strokeWidth="0.6" strokeDasharray="2 3" />
        <line x1={padL} y1={padT + innerH / 2} x2={width - padR} y2={padT + innerH / 2} stroke="var(--rule-muted)" strokeWidth="0.6" strokeDasharray="2 3" />
        <line x1={padL} y1={padT + innerH} x2={width - padR} y2={padT + innerH} stroke="var(--rule-muted)" strokeWidth="0.6" strokeDasharray="2 3" />

        {/* Y-axis min/max mono labels */}
        <text x={padL - 6} y={padT + 4} textAnchor="end" fontSize="10" fontFamily="var(--font-mono)" fill="var(--ink-2)">
          {maxVal.toFixed(1)}
        </text>
        <text x={padL - 6} y={padT + innerH + 3} textAnchor="end" fontSize="10" fontFamily="var(--font-mono)" fill="var(--ink-2)">
          {minVal.toFixed(1)}
        </text>

        {/* 1.25px --iso data line (Tufte style, no box, no legend) */}
        <polyline
          fill="none"
          stroke="var(--iso)"
          strokeWidth="1.25"
          points={polylinePts}
        />

        {/* Min / Max / Latest point annotations */}
        <circle cx={coords[minIdx].x} cy={coords[minIdx].y} r="2.2" fill="var(--ink)" />
        <circle cx={coords[maxIdx].x} cy={coords[maxIdx].y} r="2.2" fill="var(--ink)" />
        <circle cx={latest.x} cy={latest.y} r="2.6" fill="var(--iso)" />
        <text
          x={latest.x + 6}
          y={latest.y + 3}
          fontSize="10"
          fontFamily="var(--font-mono)"
          fill="var(--ink)"
        >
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
        <div className="flex justify-between font-mono-tabular text-[11px] text-[var(--ink-2)] pt-1">
          <span>{xStartLabel}</span>
          <span>Shared Time Axis (IST)</span>
          <span>{xEndLabel}</span>
        </div>
      )}
    </div>
  );
}
