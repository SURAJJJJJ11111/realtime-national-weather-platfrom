"use client";
import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import BulletinShell from "@/components/bulletin/BulletinShell";
import { formatDateBulletin, formatTimeIST, severityWord } from "@/lib/bulletin";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

interface CitizenReportItem {
  id: string;
  title: string;
  description: string;
  source_type: string;
  verification_status: string;
  credibility_score: number;
  created_at: string | null;
}

interface VerificationHistoryItem {
  id: string;
  report_id: string;
  credibility_score: number;
  text_score: number | null;
  source_reliability_score: number | null;
  location_consistency_score: number | null;
  physical_plausibility_score: number | null;
  outcome: string;
  explanation: string | null;
  api_reference_temp: number | null;
  reviewed_by_human: boolean;
  created_at: string | null;
}

interface IotReadingItem {
  station_id: string;
  station_name: string;
  city: string | null;
  state: string;
  is_simulated: boolean;
  temperature: number | null;
  humidity: number | null;
  pressure: number | null;
  rain_mm: number | null;
  recorded_at: string | null;
}

interface ApiEvidenceItem {
  provider: string;
  city: string | null;
  state: string | null;
  temperature: number | null;
  humidity: number | null;
  pressure: number | null;
  wind_speed: number | null;
  rain_1h: number | null;
  weather_condition: string | null;
  recorded_at: string | null;
}

interface LinkedAlertItem {
  id: string;
  title: string;
  severity: string;
  level: string;
  source_type: string;
  is_active: boolean;
  created_at: string | null;
  expires_at: string | null;
}

interface EventDetail {
  id: string;
  title: string;
  description?: string | null;
  category: string;
  city?: string | null;
  district?: string | null;
  state: string;
  latitude: number;
  longitude: number;
  severity: number;
  verification_status: string;
  credibility_score: number;
  report_count: number;
  source_count: number;
  risk_level?: string | null;
  is_demo?: boolean;
  issued_by?: string | null;
  data_source?: string | null;
  linked_alerts?: LinkedAlertItem[];
  source_breakdown?: Record<string, number>;
  citizen_reports?: CitizenReportItem[];
  verification_history?: VerificationHistoryItem[];
  iot_readings?: IotReadingItem[];
  api_readings?: ApiEvidenceItem[];
  created_at: string;
  updated_at: string;
}

export default function EventDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [event, setEvent] = useState<EventDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);

  useEffect(() => {
    if (!id) return;
    fetch(`${API_BASE}/api/v1/weather/events/${id}`)
      .then((r) => {
        if (r.status === 404) {
          setNotFound(true);
          return null;
        }
        return r.ok ? r.json() : null;
      })
      .then((data) => {
        if (data) setEvent(data);
      })
      .finally(() => setLoading(false));
  }, [id]);

  const distName = event?.district ?? event?.city ?? "";
  const mapHref = event
    ? `/map?state=${encodeURIComponent(event.state)}${distName ? `&district=${encodeURIComponent(distName)}` : ""}`
    : "/map";

  return (
    <BulletinShell issuedAt={event?.updated_at}>
      <div className="max-w-4xl space-y-6">
        <div className="flex items-center justify-between">
          <Link href="/events" className="text-xs font-medium text-[#1d4ed8] dark:text-blue-400 hover:underline">
            &larr; Back to Events
          </Link>
          {event && (
            <Link
              href={mapHref}
              className="px-3 py-1.5 text-xs font-medium rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-[#1d4ed8] dark:text-blue-400 hover:bg-slate-50 dark:hover:bg-slate-800"
            >
              View on Map
            </Link>
          )}
        </div>

        {loading && (
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md p-6 animate-pulse space-y-3">
            <div className="h-6 w-2/3 bg-slate-200 dark:bg-slate-800 rounded" />
            <div className="h-4 w-full bg-slate-100 dark:bg-slate-800 rounded" />
          </div>
        )}

        {notFound && !loading && (
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md p-6 text-sm text-slate-600 dark:text-slate-400">
            Weather event not found.
          </div>
        )}

        {event && (
          <>
            <article className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md p-6 space-y-5">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="inline-flex px-2.5 py-0.5 text-xs font-medium rounded-md border bg-blue-50 text-[#1d4ed8] border-blue-200 dark:bg-blue-950/60 dark:text-blue-300 dark:border-blue-800">
                    {severityWord(event.severity)} · {event.category}
                  </span>
                  {event.is_demo && (
                    <span className="inline-flex px-2 py-0.5 text-[11px] font-mono rounded border border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-300">
                      DEMO / SYNTHETIC
                    </span>
                  )}
                </div>
                <h1 className="text-2xl font-semibold text-slate-900 dark:text-white mt-2">{event.title}</h1>
                <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">{event.description || "—"}</p>
              </div>

              <dl className="divide-y divide-slate-200 dark:divide-slate-800 border-t border-b border-slate-200 dark:border-slate-800 text-sm">
                <div className="py-3 grid grid-cols-3 gap-4">
                  <dt className="text-slate-500 dark:text-slate-400">Issued By</dt>
                  <dd className="col-span-2 font-medium text-slate-900 dark:text-slate-100">
                    {event.issued_by ?? "NWIP Automated Advisory Engine"}
                  </dd>
                </div>
                <div className="py-3 grid grid-cols-3 gap-4">
                  <dt className="text-slate-500 dark:text-slate-400">Data Source</dt>
                  <dd className="col-span-2 text-slate-900 dark:text-slate-100">
                    {event.data_source ?? "Live OpenWeatherMap API"}
                  </dd>
                </div>
                <div className="py-3 grid grid-cols-3 gap-4">
                  <dt className="text-slate-500 dark:text-slate-400">ML Risk Level</dt>
                  <dd className="col-span-2 font-mono uppercase text-xs text-slate-900 dark:text-slate-100">
                    {event.risk_level ?? "evaluating"}
                  </dd>
                </div>
                <div className="py-3 grid grid-cols-3 gap-4">
                  <dt className="text-slate-500 dark:text-slate-400">Location</dt>
                  <dd className="col-span-2 text-slate-900 dark:text-slate-100">
                    {[event.city, event.district, event.state].filter(Boolean).join(", ")}
                  </dd>
                </div>
                <div className="py-3 grid grid-cols-3 gap-4">
                  <dt className="text-slate-500 dark:text-slate-400">Source Breakdown</dt>
                  <dd className="col-span-2 font-mono text-xs text-slate-900 dark:text-slate-100">
                    Citizen: {event.source_breakdown?.citizen ?? 0} · IoT: {event.source_breakdown?.iot ?? 0} · API: {event.source_breakdown?.api ?? 0} · Social: {event.source_breakdown?.social ?? 0}
                  </dd>
                </div>
                <div className="py-3 grid grid-cols-3 gap-4">
                  <dt className="text-slate-500 dark:text-slate-400">Credibility Score</dt>
                  <dd className="col-span-2 font-mono text-slate-900 dark:text-slate-100">
                    {Math.round(event.credibility_score * 100)}% ({event.verification_status})
                  </dd>
                </div>
                <div className="py-3 grid grid-cols-3 gap-4">
                  <dt className="text-slate-500 dark:text-slate-400">Timeline (IST)</dt>
                  <dd className="col-span-2 font-mono text-xs text-slate-700 dark:text-slate-300">
                    Reported {formatDateBulletin(event.created_at)} {formatTimeIST(event.created_at)} · Updated {formatDateBulletin(event.updated_at)} {formatTimeIST(event.updated_at)}
                  </dd>
                </div>
              </dl>
            </article>

            {/* Linked Platform / Official Advisories */}
            {event.linked_alerts && event.linked_alerts.length > 0 && (
              <section className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md p-5 space-y-3">
                <h2 className="text-sm font-semibold text-slate-900 dark:text-white">Linked Advisories</h2>
                <div className="divide-y divide-slate-200 dark:divide-slate-800">
                  {event.linked_alerts.map((al) => (
                    <div key={al.id} className="py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs">
                      <div>
                        <span className="font-medium text-slate-900 dark:text-white">{al.title}</span>
                        <span className="ml-2 font-mono text-[11px] text-slate-500 dark:text-slate-400">
                          [{al.level}] · {al.is_active ? "Active" : "Expired"}
                        </span>
                      </div>
                      <span className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                        {al.created_at ? `${formatDateBulletin(al.created_at)} ${formatTimeIST(al.created_at)} IST` : "—"}
                      </span>
                    </div>
                  ))}
                </div>
              </section>
            )}

            {/* Live Weather API Evidence */}
            <section className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md p-5 space-y-3">
              <h2 className="text-sm font-semibold text-slate-900 dark:text-white">Live Weather API Evidence</h2>
              {!event.api_readings?.length ? (
                <p className="text-xs text-slate-500 dark:text-slate-400">No nearby live API reference readings recorded.</p>
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  {event.api_readings.map((ar, idx) => (
                    <div key={`${ar.city ?? idx}-${ar.recorded_at ?? idx}`} className="p-3 rounded border border-slate-200 dark:border-slate-800 text-xs space-y-1">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-slate-900 dark:text-white">{ar.city ?? "—"}, {ar.state ?? "—"}</span>
                        <span className="px-1.5 py-0.5 rounded font-mono text-[10px] bg-blue-50 text-[#1d4ed8] dark:bg-blue-950/60 dark:text-blue-300">
                          {ar.provider.toUpperCase()}
                        </span>
                      </div>
                      <div className="font-mono text-slate-700 dark:text-slate-300">
                        Temp: {ar.temperature != null ? `${ar.temperature.toFixed(1)}°C` : "—"} · Hum: {ar.humidity ?? "—"}% · Wind: {ar.wind_speed != null ? `${ar.wind_speed.toFixed(1)} km/h` : "—"}
                      </div>
                      <div className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                        {ar.weather_condition ?? "—"} · {ar.recorded_at ? `${formatDateBulletin(ar.recorded_at)} ${formatTimeIST(ar.recorded_at)} IST` : "—"}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>

            {/* Nearby IoT Station Readings */}
            <section className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md p-5 space-y-3">
              <h2 className="text-sm font-semibold text-slate-900 dark:text-white">Nearby IoT Station Readings</h2>
              {!event.iot_readings?.length ? (
                <p className="text-xs text-slate-500 dark:text-slate-400">No nearby IoT station readings recorded for this location.</p>
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  {event.iot_readings.map((sr) => (
                    <div key={sr.station_id} className="p-3 rounded border border-slate-200 dark:border-slate-800 text-xs space-y-1">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-slate-900 dark:text-white">{sr.station_id} · {sr.station_name}</span>
                        <span className={`px-1.5 py-0.5 rounded font-mono text-[10px] ${sr.is_simulated ? "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300" : "bg-blue-50 text-[#1d4ed8] dark:bg-blue-950/60 dark:text-blue-300"}`}>
                          {sr.is_simulated ? "SIMULATED [S]" : "HARDWARE IOT"}
                        </span>
                      </div>
                      <div className="font-mono text-slate-700 dark:text-slate-300">
                        Temp: {sr.temperature ?? "—"}°C · Hum: {sr.humidity ?? "—"}% · Pres: {sr.pressure ?? "—"} hPa
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>

            {/* Citizen Reports & Verification History */}
            <section className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md p-5 space-y-3">
              <h2 className="text-sm font-semibold text-slate-900 dark:text-white">Citizen Reports &amp; Verification History</h2>
              {!event.citizen_reports?.length ? (
                <p className="text-xs text-slate-500 dark:text-slate-400">No individual citizen reports linked to this event.</p>
              ) : (
                <div className="divide-y divide-slate-200 dark:divide-slate-800">
                  {event.citizen_reports.map((rep) => {
                    const vr = event.verification_history?.find((v) => v.report_id === rep.id);
                    return (
                      <div key={rep.id} className="py-3 space-y-1.5">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-sm font-medium text-slate-900 dark:text-white">{rep.title}</span>
                          <span className="font-mono text-xs text-slate-600 dark:text-slate-300">
                            {rep.source_type} · {rep.verification_status} ({Math.round(rep.credibility_score * 100)}%)
                          </span>
                        </div>
                        <p className="text-xs text-slate-600 dark:text-slate-400">{rep.description}</p>
                        {vr && (
                          <div className="p-2.5 rounded bg-slate-50 dark:bg-slate-800/60 text-[11px] font-mono text-slate-600 dark:text-slate-300 space-y-1">
                            <div>
                              Text: {vr.text_score ?? "—"} · Source: {vr.source_reliability_score ?? "—"} · Location: {vr.location_consistency_score ?? "—"} · Physical: {vr.physical_plausibility_score ?? "—"}
                              {vr.reviewed_by_human ? " · Human Reviewed" : ""}
                            </div>
                            {vr.explanation && <div className="font-sans text-slate-500 dark:text-slate-400">{vr.explanation}</div>}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </section>
          </>
        )}
      </div>
    </BulletinShell>
  );
}
