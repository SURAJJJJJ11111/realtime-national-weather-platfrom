"use client";
import { useState, useEffect } from "react";
import Link from "next/link";
import {
  CloudRain, TrendingUp, BarChart2, Activity
} from "lucide-react";
import {
  AreaChart, Area, BarChart, Bar, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, PieChart, Pie, Cell, Legend, LineChart, Line
} from "recharts";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function apiFetch(path: string) {
  try {
    const r = await fetch(`${API_BASE}/api/v1${path}`, { cache: "no-store" });
    return r.ok ? r.json() : null;
  } catch { return null; }
}

const CATEGORY_COLORS: Record<string, string> = {
  Rainfall: "#3b82f6", Thunderstorm: "#7c3aed", Flood: "#0891b2",
  Heatwave: "#dc2626", Fog: "#64748b", DustStorm: "#d97706", StrongWind: "#0d9488",
};

export default function AnalyticsPage() {
  const [summary, setSummary] = useState<any>(null);
  const [eventsData, setEventsData] = useState<any>(null);
  const [rainfallData, setRainfallData] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function load() {
      const [s, ev, rain] = await Promise.all([
        apiFetch("/analytics/summary"),
        apiFetch("/analytics/events"),
        apiFetch("/analytics/rainfall"),
      ]);
      if (s) setSummary(s);
      if (ev) setEventsData(ev);
      if (rain) setRainfallData(rain.trend ?? []);
      setLoading(false);
    }
    load();
  }, []);

  const catPie = (eventsData?.by_category ?? []).map((d: any) => ({
    name: d.category, value: d.count, fill: CATEGORY_COLORS[d.category] ?? "#64748b",
  }));

  const stateBars = (eventsData?.by_state ?? []).slice(0, 10);

  return (
    <div className="min-h-screen bg-slate-950">
      <nav className="sticky top-0 z-40 bg-slate-950/90 backdrop-blur border-b border-slate-800">
        <div className="max-w-7xl mx-auto px-4 h-14 flex items-center justify-between">
          <div className="flex items-center gap-6">
            <Link href="/" className="flex items-center gap-2 text-slate-300 hover:text-white text-sm font-medium">
              <CloudRain className="w-4 h-4 text-blue-400" /> NWIP
            </Link>
            <Link href="/dashboard" className="text-slate-400 hover:text-white text-sm">Dashboard</Link>
            <Link href="/map" className="text-slate-400 hover:text-white text-sm">Map</Link>
            <Link href="/analytics" className="text-white text-sm font-medium border-b-2 border-blue-500 pb-0.5">Analytics</Link>
          </div>
        </div>
      </nav>

      <div className="max-w-7xl mx-auto px-4 py-8">
        <div className="mb-8">
          <h1 className="text-2xl font-bold text-white">Weather Intelligence Analytics</h1>
          <p className="text-slate-400 text-sm mt-1">All statistics derived from live database records</p>
        </div>

        {loading ? (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8 animate-pulse">
            {[...Array(4)].map((_, i) => <div key={i} className="h-24 bg-slate-800/50 rounded-xl" />)}
          </div>
        ) : (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
            {[
              { label: "Total Events", val: summary?.events?.total ?? 0, icon: <Activity className="w-5 h-5" />, color: "text-blue-400" },
              { label: "Verified", val: summary?.events?.verified ?? 0, icon: <TrendingUp className="w-5 h-5" />, color: "text-green-400" },
              { label: "Total Reports", val: summary?.reports?.total ?? 0, icon: <BarChart2 className="w-5 h-5" />, color: "text-purple-400" },
              { label: "Active Stations", val: summary?.stations?.active ?? 0, icon: <Activity className="w-5 h-5" />, color: "text-cyan-400" },
            ].map(({ label, val, icon, color }) => (
              <div key={label} className="bg-slate-900 border border-slate-800 rounded-xl p-5">
                <div className={`${color} mb-3`}>{icon}</div>
                <div className="text-2xl font-bold text-white">{val}</div>
                <div className="text-xs text-slate-400 mt-0.5">{label}</div>
              </div>
            ))}
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
          {/* Category pie */}
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
            <h2 className="text-sm font-semibold text-white mb-4">Events by Category</h2>
            {catPie.length === 0 ? (
              <div className="h-48 flex items-center justify-center text-slate-500 text-sm">No data yet</div>
            ) : (
              <ResponsiveContainer width="100%" height={240}>
                <PieChart>
                  <Pie data={catPie} cx="50%" cy="50%" outerRadius={90} paddingAngle={2} dataKey="value">
                    {catPie.map((d: any) => <Cell key={d.name} fill={d.fill} />)}
                  </Pie>
                  <Tooltip contentStyle={{ background: "#1e293b", border: "1px solid #334155", borderRadius: 8, fontSize: 12 }} />
                  <Legend iconSize={8} iconType="circle" wrapperStyle={{ fontSize: 11 }} />
                </PieChart>
              </ResponsiveContainer>
            )}
          </div>

          {/* State bar chart */}
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
            <h2 className="text-sm font-semibold text-white mb-4">Top States by Event Count</h2>
            {stateBars.length === 0 ? (
              <div className="h-48 flex items-center justify-center text-slate-500 text-sm">No data yet</div>
            ) : (
              <ResponsiveContainer width="100%" height={240}>
                <BarChart data={stateBars} margin={{ top: 0, right: 0, left: -20, bottom: 40 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="state" tick={{ fontSize: 9, fill: "#94a3b8" }} angle={-35} textAnchor="end" />
                  <YAxis tick={{ fontSize: 10, fill: "#94a3b8" }} />
                  <Tooltip contentStyle={{ background: "#1e293b", border: "1px solid #334155", borderRadius: 8, fontSize: 12 }} />
                  <Bar dataKey="count" name="Events" fill="#3b82f6" radius={[3, 3, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        {/* Rainfall trend */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-white mb-1">Rainfall Trend (Sensor Readings)</h2>
          <p className="text-xs text-slate-500 mb-4">Average daily rainfall (mm) from IoT station readings</p>
          {rainfallData.length === 0 ? (
            <div className="h-48 flex items-center justify-center text-slate-500 text-sm">
              No sensor data yet · start the IoT station simulator to generate readings
            </div>
          ) : (
            <ResponsiveContainer width="100%" height={200}>
              <AreaChart data={rainfallData} margin={{ top: 0, right: 0, left: -20, bottom: 0 }}>
                <defs>
                  <linearGradient id="rainGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.3} />
                    <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="date" tick={{ fontSize: 10, fill: "#94a3b8" }} />
                <YAxis tick={{ fontSize: 10, fill: "#94a3b8" }} />
                <Tooltip contentStyle={{ background: "#1e293b", border: "1px solid #334155", borderRadius: 8, fontSize: 12 }} />
                <Area type="monotone" dataKey="avg_rain_mm" name="Avg Rainfall (mm)" stroke="#3b82f6" fill="url(#rainGrad)" strokeWidth={2} />
              </AreaChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>
    </div>
  );
}
