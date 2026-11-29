"use client";
import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import BulletinShell from "@/components/bulletin/BulletinShell";
import {
  formatDateBulletin,
  formatTimeIST,
  severityClass,
  severityWord,
} from "@/lib/bulletin";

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
      <div className="mb-4">
        <Link href="/events" className="font-label">
          &larr; Back to Events Register
        </Link>
      </div>

      {loading && <p className="font-label text-[var(--ink-2)]">Updating...</p>}

      {notFound && !loading && (
        <p className="py-6 border-t border-[var(--rule)] text-sm text-[var(--ink-2)]">
          Bulletin entry not found as of {formatTimeIST()} IST.
        </p>
      )}

      {event && (
        <article className="max-w-3xl">
          <div className="section-rule">
            <span className={`font-label ${severityClass(event.severity)}`}>
              {severityWord(event.severity)} · {event.category}
            </span>
            <h1 className="text-3xl font-bold mt-1 leading-tight">{event.title}</h1>
            <p className="mt-2 text-lg text-[var(--ink-2)]">
              {event.description ||
                `${event.category} event recorded in ${event.city ? `${event.city}, ` : ""}${event.state}.`}
            </p>
          </div>

          {/* Definition-list specification block */}
          <dl className="mt-6 border-t-2 border-b border-[var(--rule)] divide-y divide-[var(--rule-muted)]">
            <div className="py-2.5 grid grid-cols-3 gap-4">
              <dt className="font-label text-[var(--ink-2)]">Category</dt>
              <dd className="col-span-2">{event.category}</dd>
            </div>
            <div className="py-2.5 grid grid-cols-3 gap-4">
              <dt className="font-label text-[var(--ink-2)]">Severity</dt>
              <dd className={`col-span-2 ${severityClass(event.severity)}`}>
                {severityWord(event.severity)} ({event.severity} / 5)
              </dd>
            </div>
            <div className="py-2.5 grid grid-cols-3 gap-4">
              <dt className="font-label text-[var(--ink-2)]">Location<sup>1</sup></dt>
              <dd className="col-span-2 font-mono-tabular text-sm">
                {[event.city, event.district, event.state].filter(Boolean).join(", ")} (
                {event.latitude.toFixed(2)}°N, {event.longitude.toFixed(2)}°E)
              </dd>
            </div>
            <div className="py-2.5 grid grid-cols-3 gap-4">
              <dt className="font-label text-[var(--ink-2)]">Sources</dt>
              <dd className="col-span-2 font-mono-tabular text-sm">
                {event.source_count} independent source type(s) · {event.report_count} total report(s)
              </dd>
            </div>
            <div className="py-2.5 grid grid-cols-3 gap-4">
              <dt className="font-label text-[var(--ink-2)]">Verifier Score</dt>
              <dd className="col-span-2 font-mono-tabular text-sm">
                {Math.round(event.credibility_score * 100)}% ({event.verification_status})
              </dd>
            </div>
            <div className="py-2.5 grid grid-cols-3 gap-4">
              <dt className="font-label text-[var(--ink-2)]">First Reported</dt>
              <dd className="col-span-2 font-mono-tabular text-sm">
                {formatDateBulletin(event.created_at)} · {formatTimeIST(event.created_at)} IST
              </dd>
            </div>
            <div className="py-2.5 grid grid-cols-3 gap-4">
              <dt className="font-label text-[var(--ink-2)]">Last Evidence</dt>
              <dd className="col-span-2 font-mono-tabular text-sm">
                {formatDateBulletin(event.updated_at)} · {formatTimeIST(event.updated_at)} IST
              </dd>
            </div>
          </dl>

          {/* Simple dated timeline with rules */}
          <section className="mt-8">
            <div className="section-rule mb-3">
              <span className="font-label text-[var(--ink-2)] block">Chronology</span>
              <h2 className="text-xl font-semibold">Evidence Timeline</h2>
            </div>
            <ul className="divide-y divide-[var(--rule-muted)] border-t border-b border-[var(--rule)]">
              <li className="py-2.5 flex justify-between gap-4">
                <span>Initial report logged and classified as {event.category}</span>
                <span className="font-mono-tabular text-xs text-[var(--ink-2)] shrink-0">
                  {formatDateBulletin(event.created_at)} {formatTimeIST(event.created_at)} IST
                </span>
              </li>
              <li className="py-2.5 flex justify-between gap-4">
                <span>
                  Verification status set to <strong>{event.verification_status}</strong> ({event.report_count} report(s))
                </span>
                <span className="font-mono-tabular text-xs text-[var(--ink-2)] shrink-0">
                  {formatDateBulletin(event.updated_at)} {formatTimeIST(event.updated_at)} IST
                </span>
              </li>
            </ul>
          </section>
        </article>
      )}
    </BulletinShell>
  );
}
