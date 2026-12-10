"use client";
import { FormEvent, useState } from "react";
import Link from "next/link";
import BulletinShell from "@/components/bulletin/BulletinShell";
import { extractErrorMessage, getCookie } from "@/lib/apiError";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const INDIAN_STATES = [
  "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh",
  "Delhi", "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand",
  "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur",
  "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan",
  "Sikkim", "Tamil Nadu", "Telangana", "Tripura", "Uttar Pradesh",
  "Uttarakhand", "West Bengal", "Jammu & Kashmir", "Ladakh",
];

const CATEGORIES = ["Rainfall", "Thunderstorm", "Flood", "Heatwave", "Fog", "DustStorm", "StrongWind"];

export default function ReportPage() {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [state, setState] = useState("");
  const [city, setCity] = useState("");
  const [category, setCategory] = useState("");
  const [latitude, setLatitude] = useState("");
  const [longitude, setLongitude] = useState("");
  const [photo, setPhoto] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submittedId, setSubmittedId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  function detectLocation() {
    if (!navigator.geolocation) return;
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLatitude(pos.coords.latitude.toFixed(4));
        setLongitude(pos.coords.longitude.toFixed(4));
      },
      () => setError("Unable to read device coordinates.")
    );
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const fd = new FormData();
      fd.append("title", title);
      fd.append("description", description);
      fd.append("state", state);
      if (city) fd.append("city", city);
      if (category) fd.append("category", category);
      if (latitude) fd.append("latitude", latitude);
      if (longitude) fd.append("longitude", longitude);
      if (photo) fd.append("photo", photo);

      const csrf = getCookie("nwip_csrf");
      const res = await fetch(`${API_BASE}/api/v1/reports`, {
        method: "POST",
        credentials: "include",
        headers: csrf ? { "X-CSRF-Token": csrf } : undefined,
        body: fd,
      });
      if (!res.ok) {
        const err: { detail?: unknown } = await res.json().catch(() => ({}));
        throw new Error(extractErrorMessage(err.detail, `Submission failed (${res.status})`));
      }
      const data = await res.json();
      setSubmittedId(data.id);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to submit report");
    } finally {
      setSubmitting(false);
    }
  }

  const inputCls =
    "w-full px-3 py-2 text-sm rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-900 dark:text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1d4ed8]";

  return (
    <BulletinShell>
      <div className="max-w-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md p-6">
        <div className="pb-4 mb-6 border-b border-slate-200 dark:border-slate-800">
          <h1 className="text-xl font-semibold text-slate-900 dark:text-white">Submit Weather Report</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Citizen observations are verified against nearby stations and OpenWeatherMap readings.
          </p>
        </div>

        {submittedId ? (
          <div className="space-y-4">
            <p className="text-sm font-medium text-emerald-700 dark:text-emerald-400">
              Observation recorded under reference <span className="font-mono">{submittedId}</span>.
            </p>
            <div className="flex gap-3">
              <button
                type="button"
                onClick={() => {
                  setSubmittedId(null);
                  setTitle("");
                  setDescription("");
                  setPhoto(null);
                }}
                className="px-4 py-2 text-sm font-medium rounded-md bg-[#1d4ed8] text-white hover:bg-blue-800"
              >
                Submit Another
              </button>
              <Link href="/" className="px-4 py-2 text-sm font-medium rounded-md border border-slate-300 dark:border-slate-700 text-slate-700 dark:text-slate-200">
                Return to Overview
              </Link>
            </div>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="rep-title" className="block text-xs font-medium uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1">
                Headline *
              </label>
              <input id="rep-title" type="text" required minLength={5} value={title} onChange={(e) => setTitle(e.target.value)} className={inputCls} placeholder="Heavy rainfall and street waterlogging" />
            </div>

            <div>
              <label htmlFor="rep-desc" className="block text-xs font-medium uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1">
                Description *
              </label>
              <textarea id="rep-desc" required minLength={10} rows={4} value={description} onChange={(e) => setDescription(e.target.value)} className={inputCls} placeholder="Describe observed conditions, intensity, and local impact." />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label htmlFor="rep-state" className="block text-xs font-medium uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1">
                  State / UT *
                </label>
                <select id="rep-state" required value={state} onChange={(e) => setState(e.target.value)} className={inputCls}>
                  <option value="">Select state</option>
                  {INDIAN_STATES.map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="rep-city" className="block text-xs font-medium uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1">
                  City
                </label>
                <input id="rep-city" type="text" value={city} onChange={(e) => setCity(e.target.value)} className={inputCls} placeholder="e.g. Pune" />
              </div>
            </div>

            <div>
              <label htmlFor="rep-cat" className="block text-xs font-medium uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1">
                Category
              </label>
              <select id="rep-cat" value={category} onChange={(e) => setCategory(e.target.value)} className={inputCls}>
                <option value="">Auto-classify on intake</option>
                {CATEGORIES.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>

            <div>
              <div className="flex items-center justify-between mb-1">
                <span className="text-xs font-medium uppercase tracking-wider text-slate-600 dark:text-slate-300">
                  Coordinates (Optional)
                </span>
                <button type="button" onClick={detectLocation} className="text-xs font-medium text-[#1d4ed8] dark:text-blue-400 hover:underline">
                  Use device location
                </button>
              </div>
              <div className="grid grid-cols-2 gap-4">
                <input type="number" step="any" aria-label="Latitude" value={latitude} onChange={(e) => setLatitude(e.target.value)} className={`${inputCls} font-mono`} placeholder="Latitude" />
                <input type="number" step="any" aria-label="Longitude" value={longitude} onChange={(e) => setLongitude(e.target.value)} className={`${inputCls} font-mono`} placeholder="Longitude" />
              </div>
            </div>

            <div>
              <label htmlFor="rep-photo" className="block text-xs font-medium uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1">
                Supporting Photograph (Optional)
              </label>
              <input id="rep-photo" type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => setPhoto(e.target.files?.[0] ?? null)} className="block w-full text-sm text-slate-600 dark:text-slate-300" />
              <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                Embedded EXIF and GPS location metadata are stripped from uploaded photographs prior to storage.
              </p>
            </div>

            {error && (
              <p role="alert" className="text-sm text-red-600 dark:text-red-400">{error}</p>
            )}

            <button type="submit" disabled={submitting} className="px-4 py-2 text-sm font-medium rounded-md bg-[#1d4ed8] text-white hover:bg-blue-800 disabled:opacity-50">
              {submitting ? "Submitting..." : "Submit Report"}
            </button>
          </form>
        )}
      </div>
    </BulletinShell>
  );
}
