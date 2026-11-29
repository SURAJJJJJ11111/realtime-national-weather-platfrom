"use client";
import { useState, useEffect } from "react";
import Link from "next/link";
import { CloudRain, MapPin, CheckCircle, Clock, Flag, ArrowLeft, FileText, BarChart2 } from "lucide-react";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const CATEGORY_ICONS: Record<string, string> = {
  Rainfall: "🌧️", Thunderstorm: "⛈️", Flood: "🌊",
  Heatwave: "🌡️", Fog: "🌫️", DustStorm: "🌪️", StrongWind: "💨",
};
const SEVERITY_LABELS = ["", "Low", "Moderate", "High", "Severe", "Extreme"];
const SEVERITY_COLORS = ["", "text-green-400", "text-yellow-400", "text-orange-400", "text-red-400", "text-red-600"];

export default function EventDetailPage({ params }: { params: { id: string } }) {
  const [event, setEvent] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);

  useEffect(() => {
    fetch(`${API_BASE}/api/v1/weather/events/${params.id}`)
      .then(r => { if (!r.ok) { setNotFound(true); return null; } return r.json(); })
      .then(d => { if (d) setEvent(d); setLoading(false); })
      .catch(() => { setNotFound(true); setLoading(false); });
  }, [params.id]);

  if (loading) return (
    <div className="min-h-screen bg-slate-950 flex items-center justify-center">
      <div className="w-8 h-8 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
    </div>
  );

  if (notFound || !event) return (
    <div className="min-h-screen bg-slate-950 flex items-center justify-center px-4">
      <div className="text-center">
        <div className="text-4xl mb-4">🔍</div>
        <h1 className="text-xl font-bold text-white mb-2">Event Not Found</h1>
        <p className="text-slate-400 text-sm mb-6">This event may have been removed or the ID is invalid.</p>
        <Link href="/map" className="bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium px-5 py-2.5 rounded-lg transition-colors">
          Back to Map
        </Link>
      </div>
    </div>
  );

  const icon = CATEGORY_ICONS[event.category] ?? "🌤️";
  const sevLabel = SEVERITY_LABELS[event.severity] ?? "Unknown";
  const sevColor = SEVERITY_COLORS[event.severity] ?? "text-slate-400";

  return (
    <div className="min-h-screen bg-slate-950">
      <nav className="sticky top-0 z-40 bg-slate-950/90 backdrop-blur border-b border-slate-800">
        <div className="max-w-4xl mx-auto px-4 h-14 flex items-center justify-between">
          <Link href="/map" className="flex items-center gap-2 text-slate-400 hover:text-slate-200 text-sm transition-colors">
            <ArrowLeft className="w-4 h-4" /> Back to Map
          </Link>
          <Link href="/" className="flex items-center gap-2 text-slate-300 hover:text-white text-sm font-medium">
            <CloudRain className="w-4 h-4 text-blue-400" /> NWIP
          </Link>
        </div>
      </nav>

      <div className="max-w-4xl mx-auto px-4 py-10">
        {/* Header */}
        <div className="mb-8">
          <div className="flex items-center gap-3 mb-3">
            <span className="text-3xl">{icon}</span>
            <div>
              <div className="flex items-center gap-2 flex-wrap">
                <span className="text-xs bg-slate-800 border border-slate-700 text-slate-300 px-2 py-0.5 rounded-full">{event.category}</span>
                <span className={`text-xs font-medium ${sevColor}`}>{sevLabel} severity</span>
                {event.verification_status === "accepted" ? (
                  <span className="flex items-center gap-1 text-xs text-green-400"><CheckCircle className="w-3 h-3" /> Verified</span>
                ) : event.verification_status === "flagged" ? (
                  <span className="flex items-center gap-1 text-xs text-red-400"><Flag className="w-3 h-3" /> Flagged</span>
                ) : (
                  <span className="flex items-center gap-1 text-xs text-yellow-400"><Clock className="w-3 h-3" /> Pending</span>
                )}
              </div>
            </div>
          </div>
          <h1 className="text-2xl font-bold text-white leading-tight">{event.title}</h1>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {/* Main content */}
          <div className="md:col-span-2 space-y-5">
            {event.description && (
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
                <h2 className="text-sm font-semibold text-slate-200 mb-3">Description</h2>
                <p className="text-sm text-slate-300 leading-relaxed">{event.description}</p>
              </div>
            )}

            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
              <h2 className="text-sm font-semibold text-slate-200 mb-4 flex items-center gap-2">
                <MapPin className="w-4 h-4 text-slate-400" /> Location
              </h2>
              <div className="grid grid-cols-2 gap-4 text-sm">
                <div><span className="text-slate-500 text-xs">State</span><div className="text-slate-200 mt-0.5">{event.state}</div></div>
                <div><span className="text-slate-500 text-xs">District</span><div className="text-slate-200 mt-0.5">{event.district ?? "—"}</div></div>
                <div><span className="text-slate-500 text-xs">City</span><div className="text-slate-200 mt-0.5">{event.city ?? "—"}</div></div>
                <div><span className="text-slate-500 text-xs">Coordinates</span><div className="text-slate-200 mt-0.5 font-mono text-xs">{event.latitude?.toFixed(4)}, {event.longitude?.toFixed(4)}</div></div>
              </div>
            </div>
          </div>

          {/* Sidebar */}
          <div className="space-y-5">
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
              <h2 className="text-sm font-semibold text-slate-200 mb-4">Event Details</h2>
              <div className="space-y-3 text-sm">
                <div className="flex justify-between items-center py-1.5 border-b border-slate-800">
                  <span className="text-slate-500 text-xs">Reports</span>
                  <span className="text-slate-200 font-medium flex items-center gap-1"><FileText className="w-3.5 h-3.5 text-slate-400" />{event.report_count}</span>
                </div>
                <div className="flex justify-between items-center py-1.5 border-b border-slate-800">
                  <span className="text-slate-500 text-xs">Source Types</span>
                  <span className="text-slate-200 font-medium">{event.source_count}</span>
                </div>
                <div className="flex justify-between items-center py-1.5 border-b border-slate-800">
                  <span className="text-slate-500 text-xs">Credibility</span>
                  <span className={`font-medium ${event.credibility_score >= 0.65 ? "text-green-400" : "text-yellow-400"}`}>
                    {Math.round((event.credibility_score ?? 0) * 100)}%
                  </span>
                </div>
                {event.risk_level && (
                  <div className="flex justify-between items-center py-1.5 border-b border-slate-800">
                    <span className="text-slate-500 text-xs">Risk Level</span>
                    <span className="text-slate-200 font-medium capitalize">{event.risk_level}</span>
                  </div>
                )}
                <div className="flex justify-between items-center py-1.5">
                  <span className="text-slate-500 text-xs">Last Updated</span>
                  <span className="text-slate-400 text-xs">{new Date(event.updated_at).toLocaleString()}</span>
                </div>
              </div>
            </div>

            <div className="space-y-2">
              <Link href="/map" className="flex items-center justify-center gap-2 w-full bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-medium px-3 py-2.5 rounded-lg transition-colors">
                <MapPin className="w-3.5 h-3.5" /> View on Map
              </Link>
              <Link href="/report" className="flex items-center justify-center gap-2 w-full bg-blue-600/20 hover:bg-blue-600/30 border border-blue-700/40 text-blue-300 text-xs font-medium px-3 py-2.5 rounded-lg transition-colors">
                <FileText className="w-3.5 h-3.5" /> Submit Related Report
              </Link>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
