"use client";
import { useState, useEffect } from "react";
import Link from "next/link";
import {
  CloudRain, Wind, Thermometer, Eye, AlertTriangle,
  Activity, MapPin, FileText, CheckCircle, Clock, Flag
} from "lucide-react";
import {
  AreaChart, Area, BarChart, Bar, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, PieChart, Pie, Cell, Legend
} from "recharts";

// ── types ────────────────────────────────────────────────────────────────────
interface SummaryStats {
  events: { total: number; verified: number; pending: number; flagged: number };
  reports: { total: number; citizen: number };
  stations: { active: number };
}

interface WeatherEvent {
  id: string; title: string; category: string; state: string; city?: string;
  severity: number; verification_status: string; credibility_score: number;
  created_at: string;
}

// ── constants ─────────────────────────────────────────────────────────────────
const CATEGORY_COLORS: Record<string, string> = {
  Rainfall: "#3b82f6", Thunderstorm: "#7c3aed", Flood: "#0891b2",
  Heatwave: "#dc2626", Fog: "#64748b", DustStorm: "#d97706", StrongWind: "#0d9488",
};

const CATEGORY_ICONS: Record<string, string> = {
  Rainfall: "🌧️", Thunderstorm: "⛈️", Flood: "🌊",
  Heatwave: "🌡️", Fog: "🌫️", DustStorm: "🌪️", StrongWind: "💨",
};

const SEVERITY_LABELS = ["", "Low", "Moderate", "High", "Severe", "Extreme"];
const SEVERITY_COLORS = ["", "text-green-400", "text-yellow-400", "text-orange-400", "text-red-400", "text-red-600"];

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

// ── helpers ───────────────────────────────────────────────────────────────────
function timeAgo(iso: string) {
  const diff = Date.now() - new Date(iso).getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  return `${Math.floor(hrs / 24)}d ago`;
}

async function apiFetch(path: string) {
  try {
    const r = await fetch(`${API_BASE}/api/v1${path}`, { cache: "no-store" });
    if (!r.ok) return null;
    return r.json();
  } catch { return null; }
}

// ── StatCard ──────────────────────────────────────────────────────────────────
function StatCard({
  icon, label, value, sub, color = "blue",
}: { icon: React.ReactNode; label: string; value: number | string; sub?: string; color?: string }) {
  const bg: Record<string, string> = {
    blue: "bg-blue-900/20 border-blue-800/40", green: "bg-green-900/20 border-green-800/40",
    yellow: "bg-yellow-900/20 border-yellow-800/40", red: "bg-red-900/20 border-red-800/40",
    slate: "bg-slate-800/40 border-slate-700/40",
  };
  return (
    <div className={`rounded-xl border p-5 ${bg[color] ?? bg.slate}`}>
      <div className="flex items-start justify-between mb-3">
        <span className="text-slate-400">{icon}</span>
      </div>
      <div className="text-2xl font-bold text-white mb-0.5">{value}</div>
      <div className="text-sm text-slate-400">{label}</div>
      {sub && <div className="text-xs text-slate-500 mt-1">{sub}</div>}
    </div>
  );
}

// ── EventRow ──────────────────────────────────────────────────────────────────
function EventRow({ ev }: { ev: WeatherEvent }) {
  const icon = CATEGORY_ICONS[ev.category] ?? "🌤️";
  const color = CATEGORY_COLORS[ev.category] ?? "#64748b";
  const sevLabel = SEVERITY_LABELS[ev.severity] ?? "Unknown";
  const sevColor = SEVERITY_COLORS[ev.severity] ?? "text-slate-400";
  return (
    <Link href={`/events/${ev.id}`} className="flex items-center gap-4 py-3 px-4 rounded-lg hover:bg-slate-800/60 transition-colors group">
      <span className="text-xl w-7 shrink-0">{icon}</span>
      <div className="flex-1 min-w-0">
        <div className="text-sm font-medium text-slate-200 truncate group-hover:text-white">{ev.title}</div>
        <div className="text-xs text-slate-500 mt-0.5">{ev.city ?? ev.state} · {timeAgo(ev.created_at)}</div>
      </div>
      <div className="flex items-center gap-3 shrink-0">
        <span className={`text-xs font-medium ${sevColor}`}>{sevLabel}</span>
        <span className="text-xs text-slate-500">
          {ev.verification_status === "accepted" ? (
            <CheckCircle className="w-3.5 h-3.5 text-green-400 inline" />
          ) : ev.verification_status === "flagged" ? (
            <Flag className="w-3.5 h-3.5 text-red-400 inline" />
          ) : (
            <Clock className="w-3.5 h-3.5 text-yellow-400 inline" />
          )}
        </span>
      </div>
    </Link>
  );
}

// ── Main Dashboard ────────────────────────────────────────────────────────────
export default function DashboardPage() {
  const [stats, setStats] = useState<SummaryStats | null>(null);
  const [events, setEvents] = useState<WeatherEvent[]>([]);
  const [catData, setCatData] = useState<{ category: string; count: number }[]>([]);
  const [stateData, setStateData] = useState<{ state: string; count: number }[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function load() {
      const [s, ev, an] = await Promise.all([
        apiFetch("/analytics/summary"),
        apiFetch("/weather/events?page=1&page_size=10&verification_status=accepted"),
        apiFetch("/analytics/events"),
      ]);
      if (s) setStats(s);
      if (ev) setEvents(ev.items ?? []);
      if (an) {
        setCatData(an.by_category ?? []);
        setStateData(an.by_state ?? []);
      }
      setLoading(false);
    }
    load();
    const interval = setInterval(load, 30000);
    return () => clearInterval(interval);
  }, []);

  const pieData = catData.map(d => ({ name: d.category, value: d.count }));

  return (
    <div className="min-h-screen bg-slate-950">
      {/* Nav */}
      <nav className="sticky top-0 z-40 bg-slate-950/90 backdrop-blur border-b border-slate-800">
        <div className="max-w-7xl mx-auto px-4 h-14 flex items-center justify-between">
          <div className="flex items-center gap-6">
            <Link href="/" className="flex items-center gap-2 text-slate-300 hover:text-white text-sm font-medium">
              <CloudRain className="w-4 h-4 text-blue-400" /> NWIP
            </Link>
            <Link href="/dashboard" className="text-white text-sm font-medium border-b-2 border-blue-500 pb-0.5">Dashboard</Link>
            <Link href="/map" className="text-slate-400 hover:text-white text-sm">Map</Link>
            <Link href="/analytics" className="text-slate-400 hover:text-white text-sm">Analytics</Link>
            <Link href="/report" className="text-slate-400 hover:text-white text-sm">Report</Link>
          </div>
          <div className="flex items-center gap-3">
            <span className="w-2 h-2 bg-green-400 rounded-full animate-pulse" />
            <span className="text-xs text-slate-400">Live</span>
            <Link href="/auth/login" className="text-xs bg-blue-600 hover:bg-blue-700 text-white px-3 py-1.5 rounded-lg transition-colors">Admin</Link>
          </div>
        </div>
      </nav>

      <div className="max-w-7xl mx-auto px-4 py-6">
        {/* Header */}
        <div className="mb-6">
          <h1 className="text-xl font-bold text-white">Weather Intelligence Dashboard</h1>
          <p className="text-sm text-slate-400 mt-1">Real-time overview · auto-refreshes every 30s</p>
        </div>

        {loading ? (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6 animate-pulse">
            {[...Array(4)].map((_, i) => (
              <div key={i} className="h-28 bg-slate-800/50 rounded-xl" />
            ))}
          </div>
        ) : (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
            <StatCard icon={<Activity className="w-5 h-5" />} label="Total Events" value={stats?.events.total ?? 0} color="blue" />
            <StatCard icon={<CheckCircle className="w-5 h-5" />} label="Verified" value={stats?.events.verified ?? 0} sub="Accepted events" color="green" />
            <StatCard icon={<Clock className="w-5 h-5" />} label="Pending Review" value={stats?.events.pending ?? 0} color="yellow" />
            <StatCard icon={<Eye className="w-5 h-5" />} label="Active Stations" value={stats?.stations.active ?? 0} sub="IoT sensors online" color="slate" />
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Recent verified events */}
          <div className="lg:col-span-2 bg-slate-900 border border-slate-800 rounded-xl">
            <div className="flex items-center justify-between px-5 py-4 border-b border-slate-800">
              <h2 className="text-sm font-semibold text-white">Recent Verified Events</h2>
              <Link href="/map" className="text-xs text-blue-400 hover:text-blue-300">View on map →</Link>
            </div>
            <div className="divide-y divide-slate-800/50">
              {events.length === 0 ? (
                <div className="px-5 py-10 text-center text-slate-500 text-sm">
                  No verified events yet · <Link href="/report" className="text-blue-400 hover:underline">submit a report</Link>
                </div>
              ) : (
                events.map(ev => <EventRow key={ev.id} ev={ev} />)
              )}
            </div>
          </div>

          {/* Category breakdown pie */}
          <div className="bg-slate-900 border border-slate-800 rounded-xl">
            <div className="px-5 py-4 border-b border-slate-800">
              <h2 className="text-sm font-semibold text-white">Events by Category</h2>
            </div>
            <div className="p-4">
              {pieData.length === 0 ? (
                <div className="h-48 flex items-center justify-center text-slate-500 text-sm">No data yet</div>
              ) : (
                <ResponsiveContainer width="100%" height={200}>
                  <PieChart>
                    <Pie data={pieData} cx="50%" cy="50%" innerRadius={45} outerRadius={75} paddingAngle={2} dataKey="value">
                      {pieData.map((entry) => (
                        <Cell key={entry.name} fill={CATEGORY_COLORS[entry.name] ?? "#64748b"} />
                      ))}
                    </Pie>
                    <Tooltip contentStyle={{ background: "#1e293b", border: "1px solid #334155", borderRadius: 8, fontSize: 12 }} />
                    <Legend iconSize={8} iconType="circle" wrapperStyle={{ fontSize: 11 }} />
                  </PieChart>
                </ResponsiveContainer>
              )}
            </div>
            {/* Quick links */}
            <div className="px-5 pb-5 space-y-2">
              <Link href="/report" className="flex items-center gap-2 w-full bg-blue-600/20 hover:bg-blue-600/30 border border-blue-700/40 text-blue-300 text-xs font-medium px-3 py-2.5 rounded-lg transition-colors">
                <FileText className="w-3.5 h-3.5" /> Submit a Weather Report
              </Link>
              <Link href="/map" className="flex items-center gap-2 w-full bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-medium px-3 py-2.5 rounded-lg transition-colors">
                <MapPin className="w-3.5 h-3.5" /> Open India Weather Map
              </Link>
            </div>
          </div>
        </div>

        {/* State distribution bar chart */}
        {stateData.length > 0 && (
          <div className="mt-6 bg-slate-900 border border-slate-800 rounded-xl p-5">
            <h2 className="text-sm font-semibold text-white mb-4">Events by State (Top 10)</h2>
            <ResponsiveContainer width="100%" height={200}>
              <BarChart data={stateData} margin={{ top: 0, right: 0, left: -20, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="state" tick={{ fontSize: 10, fill: "#94a3b8" }} />
                <YAxis tick={{ fontSize: 10, fill: "#94a3b8" }} />
                <Tooltip contentStyle={{ background: "#1e293b", border: "1px solid #334155", borderRadius: 8, fontSize: 12 }} />
                <Bar dataKey="count" fill="#3b82f6" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>
    </div>
  );
}
