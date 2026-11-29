"use client";
import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import BulletinShell from "@/components/bulletin/BulletinShell";
import { formatDateBulletin, formatTimeIST, severityWord } from "@/lib/bulletin";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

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

  return (
    <BulletinShell issuedAt={event?.updated_at}>
      <div className="max-w-3xl space-y-6">
        <Link href="/events" className="text-xs font-medium text-[#1d4ed8] dark:text-blue-400 hover:underline">
          &larr; Back to Events
        </Link>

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
          <article className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md p-6 space-y-6">
            <div>
              <span className="inline-flex px-2.5 py-0.5 text-xs font-medium rounded-md border bg-blue-50 text-[#1d4ed8] border-blue-200 dark:bg-blue-950/60 dark:text-blue-300 dark:border-blue-800">
                {severityWord(event.severity)} · {event.category}
              </span>
              <h1 className="text-2xl font-semibold text-slate-900 dark:text-white mt-2">{event.title}</h1>
              <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">
                {event.description || "—"}
              </p>
            </div>

            <dl className="divide-y divide-slate-200 dark:divide-slate-800 border-t border-b border-slate-200 dark:border-slate-800 text-sm">
              <div className="py-3 grid grid-cols-3 gap-4">
                <dt className="text-slate-500 dark:text-slate-400">Category</dt>
                <dd className="col-span-2 font-medium text-slate-900 dark:text-slate-100">{event.category}</dd>
              </div>
              <div className="py-3 grid grid-cols-3 gap-4">
                <dt className="text-slate-500 dark:text-slate-400">Severity</dt>
                <dd className="col-span-2 font-mono text-slate-900 dark:text-slate-100">
                  {severityWord(event.severity)} ({event.severity}/5)
                </dd>
              </div>
              <div className="py-3 grid grid-cols-3 gap-4">
                <dt className="text-slate-500 dark:text-slate-400">Location</dt>
                <dd className="col-span-2 font-mono text-slate-900 dark:text-slate-100">
                  {[event.city, event.district, event.state].filter(Boolean).join(", ")} (
                  {event.latitude.toFixed(2)}°N, {event.longitude.toFixed(2)}°E)
                </dd>
              </div>
              <div className="py-3 grid grid-cols-3 gap-4">
                <dt className="text-slate-500 dark:text-slate-400">Sources</dt>
                <dd className="col-span-2 font-mono text-slate-900 dark:text-slate-100">
                  {event.source_count} source type(s) · {event.report_count} report(s)
                </dd>
              </div>
              <div className="py-3 grid grid-cols-3 gap-4">
                <dt className="text-slate-500 dark:text-slate-400">Credibility Score</dt>
                <dd className="col-span-2 font-mono text-slate-900 dark:text-slate-100">
                  {Math.round(event.credibility_score * 100)}% ({event.verification_status})
                </dd>
              </div>
              <div className="py-3 grid grid-cols-3 gap-4">
                <dt className="text-slate-500 dark:text-slate-400">First Reported</dt>
                <dd className="col-span-2 font-mono text-slate-700 dark:text-slate-300">
                  {formatDateBulletin(event.created_at)} · {formatTimeIST(event.created_at)} IST
                </dd>
              </div>
              <div className="py-3 grid grid-cols-3 gap-4">
                <dt className="text-slate-500 dark:text-slate-400">Last Evidence</dt>
                <dd className="col-span-2 font-mono text-slate-700 dark:text-slate-300">
                  {formatDateBulletin(event.updated_at)} · {formatTimeIST(event.updated_at)} IST
                </dd>
              </div>
            </dl>
          </article>
        )}
      </div>
    </BulletinShell>
  );
}
