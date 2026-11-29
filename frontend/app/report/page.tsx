"use client";
import { FormEvent, useState } from "react";
import Link from "next/link";
import BulletinShell from "@/components/bulletin/BulletinShell";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const INDIAN_STATES = [
  "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh",
  "Delhi", "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand",
  "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur",
  "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan",
  "Sikkim", "Tamil Nadu", "Telangana", "Tripura", "Uttar Pradesh",
  "Uttarakhand", "West Bengal", "Jammu & Kashmir", "Ladakh",
];

const CATEGORIES = [
  "Rainfall", "Thunderstorm", "Flood", "Heatwave", "Fog", "DustStorm", "StrongWind",
];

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
      () => setError("Unable to read browser location.")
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

      const res = await fetch(`${API_BASE}/api/v1/reports`, {
        method: "POST",
        credentials: "include",
        body: fd,
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail ?? `Submission failed (${res.status})`);
      }
      const data = await res.json();
      setSubmittedId(data.id);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to submit report");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <BulletinShell>
      <div className="max-w-2xl">
        <div className="section-rule mb-6">
          <span className="font-label text-[var(--ink-2)] block">Citizen Observation Form</span>
          <h1 className="text-2xl font-semibold">Submit Weather Report</h1>
        </div>

        {submittedId ? (
          <div className="border-t border-b border-[var(--rule)] py-6 space-y-3">
            <p className="font-label text-[var(--ok)]">Observation Recorded</p>
            <p>
              Your report has been logged for verification under reference{" "}
              <span className="font-mono-tabular">{submittedId}</span>.
            </p>
            <div className="flex gap-4 pt-2">
              <button
                type="button"
                onClick={() => {
                  setSubmittedId(null);
                  setTitle("");
                  setDescription("");
                  setPhoto(null);
                }}
                className="btn-ink"
              >
                Submit Another
              </button>
              <Link href="/" className="btn-outline">
                Return to Bulletin
              </Link>
            </div>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-6">
            <div>
              <label htmlFor="rep-title" className="font-label block mb-1">
                01. Headline *
              </label>
              <input
                id="rep-title"
                type="text"
                required
                minLength={5}
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Heavy rainfall and street waterlogging"
                className="paper-input"
              />
            </div>

            <div>
              <label htmlFor="rep-desc" className="font-label block mb-1">
                02. Observation Description *
              </label>
              <textarea
                id="rep-desc"
                required
                minLength={10}
                rows={4}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Describe observed weather conditions, intensity, and local impact."
                className="paper-input"
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
              <div>
                <label htmlFor="rep-state" className="font-label block mb-1">
                  03. State / UT *
                </label>
                <select
                  id="rep-state"
                  required
                  value={state}
                  onChange={(e) => setState(e.target.value)}
                  className="paper-input bg-[var(--paper)]"
                >
                  <option value="">Select state</option>
                  {INDIAN_STATES.map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="rep-city" className="font-label block mb-1">
                  04. City / Locality
                </label>
                <input
                  id="rep-city"
                  type="text"
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                  placeholder="e.g. Pune"
                  className="paper-input"
                />
              </div>
            </div>

            <div>
              <label htmlFor="rep-cat" className="font-label block mb-1">
                05. Phenomenon Category
              </label>
              <select
                id="rep-cat"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="paper-input bg-[var(--paper)]"
              >
                <option value="">Auto-classify on intake</option>
                {CATEGORIES.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>

            <div>
              <div className="flex items-baseline justify-between mb-1">
                <span className="font-label">06. Coordinates (Optional)</span>
                <button
                  type="button"
                  onClick={detectLocation}
                  className="bg-transparent border-0 p-0 underline cursor-pointer font-label"
                >
                  Use Device Coordinates
                </button>
              </div>
              <div className="grid grid-cols-2 gap-6">
                <input
                  type="number"
                  step="any"
                  aria-label="Latitude"
                  value={latitude}
                  onChange={(e) => setLatitude(e.target.value)}
                  placeholder="Latitude (e.g. 28.61)"
                  className="paper-input font-mono-tabular"
                />
                <input
                  type="number"
                  step="any"
                  aria-label="Longitude"
                  value={longitude}
                  onChange={(e) => setLongitude(e.target.value)}
                  placeholder="Longitude (e.g. 77.21)"
                  className="paper-input font-mono-tabular"
                />
              </div>
            </div>

            <div>
              <label htmlFor="rep-photo" className="font-label block mb-1">
                07. Supporting Photograph (Optional)
              </label>
              <input
                id="rep-photo"
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={(e) => setPhoto(e.target.files?.[0] ?? null)}
                className="block w-full text-sm py-2 border-b border-[var(--rule)]"
              />
              <p className="mt-1.5 text-xs text-[var(--ink-2)]">
                Note: Embedded EXIF and GPS location metadata are stripped from uploaded photographs prior to storage.
              </p>
            </div>

            {error && (
              <p role="alert" className="text-sm text-[var(--alert)] border-l-2 border-[var(--alert)] pl-3">
                {error}
              </p>
            )}

            <div className="pt-2">
              <button type="submit" disabled={submitting} className="btn-ink">
                {submitting ? "Updating..." : "08. Submit Observation"}
              </button>
            </div>
          </form>
        )}
      </div>
    </BulletinShell>
  );
}
