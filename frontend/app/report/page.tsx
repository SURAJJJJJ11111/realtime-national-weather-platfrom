"use client";
import { useState, FormEvent } from "react";
import Link from "next/link";
import { CloudRain, Upload, MapPin, CheckCircle, AlertCircle, Loader2 } from "lucide-react";

const CATEGORIES = ["Rainfall","Thunderstorm","Flood","Heatwave","Fog","DustStorm","StrongWind"];
const STATES = [
  "Andhra Pradesh","Arunachal Pradesh","Assam","Bihar","Chhattisgarh","Goa","Gujarat","Haryana",
  "Himachal Pradesh","Jharkhand","Karnataka","Kerala","Madhya Pradesh","Maharashtra","Manipur",
  "Meghalaya","Mizoram","Nagaland","Odisha","Punjab","Rajasthan","Sikkim","Tamil Nadu",
  "Telangana","Tripura","Uttar Pradesh","Uttarakhand","West Bengal",
  "Andaman and Nicobar Islands","Chandigarh","Dadra and Nagar Haveli","Delhi","Jammu and Kashmir",
  "Ladakh","Lakshadweep","Puducherry",
];

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

type SubmitState = "idle" | "loading" | "success" | "error";

function Field({ label, required, children, hint }: { label: string; required?: boolean; children: React.ReactNode; hint?: string }) {
  return (
    <div>
      <label className="block text-sm font-medium text-slate-300 mb-1.5">
        {label} {required && <span className="text-red-400">*</span>}
      </label>
      {children}
      {hint && <p className="text-xs text-slate-500 mt-1">{hint}</p>}
    </div>
  );
}

export default function ReportPage() {
  const [form, setForm] = useState({
    title: "", description: "", category: "", state: "", district: "",
    city: "", latitude: "", longitude: "", reported_at: "",
  });
  const [photo, setPhoto] = useState<File | null>(null);
  const [submitState, setSubmitState] = useState<SubmitState>("idle");
  const [errorMsg, setErrorMsg] = useState("");
  const [reportId, setReportId] = useState("");

  function set(key: string, val: string) {
    setForm(f => ({ ...f, [key]: val }));
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!form.title.trim() || !form.description.trim() || !form.state) {
      setErrorMsg("Please fill in all required fields.");
      return;
    }
    setSubmitState("loading");
    setErrorMsg("");

    const fd = new FormData();
    Object.entries(form).forEach(([k, v]) => { if (v) fd.append(k, v); });
    if (photo) fd.append("photo", photo);

    try {
      const res = await fetch(`${API_BASE}/api/v1/reports`, { method: "POST", body: fd });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail ?? "Submission failed");
      }
      const data = await res.json();
      setReportId(data.id);
      setSubmitState("success");
    } catch (err: any) {
      setErrorMsg(err.message ?? "Could not submit report. Please try again.");
      setSubmitState("error");
    }
  }

  if (submitState === "success") {
    return (
      <div className="min-h-screen bg-slate-950 flex items-center justify-center px-4">
        <div className="max-w-md w-full text-center">
          <div className="w-16 h-16 bg-green-900/40 border border-green-700 rounded-full flex items-center justify-center mx-auto mb-5">
            <CheckCircle className="w-8 h-8 text-green-400" />
          </div>
          <h1 className="text-2xl font-bold text-white mb-3">Report Submitted!</h1>
          <p className="text-slate-400 mb-2 text-sm leading-relaxed">
            Your report has been received and queued for AI verification.
            It will appear on the public map once verified.
          </p>
          {reportId && <p className="text-xs text-slate-500 mb-6 font-mono">Report ID: {reportId.slice(0,8)}…</p>}
          <div className="flex flex-col sm:flex-row gap-3 justify-center">
            <Link href="/map" className="bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium px-5 py-2.5 rounded-lg transition-colors">View Map</Link>
            <button onClick={() => { setSubmitState("idle"); setForm({ title:"",description:"",category:"",state:"",district:"",city:"",latitude:"",longitude:"",reported_at:"" }); setPhoto(null); }}
              className="bg-slate-800 hover:bg-slate-700 text-slate-200 text-sm font-medium px-5 py-2.5 rounded-lg transition-colors">
              Submit Another
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-950">
      {/* Nav */}
      <nav className="sticky top-0 z-40 bg-slate-950/90 backdrop-blur border-b border-slate-800">
        <div className="max-w-3xl mx-auto px-4 h-14 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2 text-slate-300 hover:text-white text-sm font-medium">
            <CloudRain className="w-4 h-4 text-blue-400" /> NWIP
          </Link>
          <div className="flex items-center gap-4">
            <Link href="/dashboard" className="text-slate-400 hover:text-white text-sm">Dashboard</Link>
            <Link href="/map" className="text-slate-400 hover:text-white text-sm">Map</Link>
          </div>
        </div>
      </nav>

      <div className="max-w-3xl mx-auto px-4 py-10">
        <div className="mb-8">
          <h1 className="text-2xl font-bold text-white mb-2">Submit a Weather Report</h1>
          <p className="text-slate-400 text-sm leading-relaxed">
            Help build India's weather intelligence network. All reports are verified by our AI pipeline
            before appearing on the public map. You may report anonymously.
          </p>
        </div>

        {/* AI pipeline info */}
        <div className="bg-blue-900/20 border border-blue-800/40 rounded-xl p-4 mb-8">
          <p className="text-xs text-blue-300 font-medium mb-1">How your report is processed</p>
          <p className="text-xs text-blue-200/70 leading-relaxed">
            Your report is validated → cleaned → classified into one of 7 weather categories →
            credibility-scored against API and sensor data → checked for duplicates →
            stored securely. Verified reports appear on the live India map.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-6">
          {/* Basic info */}
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-5">
            <h2 className="text-sm font-semibold text-slate-200">Report Details</h2>
            <Field label="Report Title" required hint="Brief description, e.g. 'Heavy rainfall in Ludhiana'">
              <input type="text" value={form.title} onChange={e => set("title", e.target.value)}
                placeholder="Heavy rainfall causing flooding on main road"
                className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2.5 text-sm text-slate-200 placeholder-slate-500 focus:outline-none focus:border-blue-500 transition-colors" />
            </Field>
            <Field label="Description" required hint="Include what you observed, when it started, and any impacts">
              <textarea value={form.description} onChange={e => set("description", e.target.value)} rows={4}
                placeholder="Describe what you observed in detail — weather conditions, estimated intensity, areas affected, any damage..."
                className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2.5 text-sm text-slate-200 placeholder-slate-500 focus:outline-none focus:border-blue-500 transition-colors resize-none" />
            </Field>
            <Field label="Weather Category" hint="Leave blank to let AI classify automatically">
              <select value={form.category} onChange={e => set("category", e.target.value)}
                className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2.5 text-sm text-slate-300 focus:outline-none focus:border-blue-500 transition-colors">
                <option value="">Auto-classify (recommended)</option>
                {CATEGORIES.map(c => <option key={c} value={c}>{c}</option>)}
              </select>
            </Field>
          </div>

          {/* Location */}
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-5">
            <h2 className="text-sm font-semibold text-slate-200 flex items-center gap-2">
              <MapPin className="w-4 h-4 text-slate-400" /> Location
            </h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
              <Field label="State" required>
                <select value={form.state} onChange={e => set("state", e.target.value)}
                  className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2.5 text-sm text-slate-300 focus:outline-none focus:border-blue-500 transition-colors">
                  <option value="">Select state…</option>
                  {STATES.map(s => <option key={s} value={s}>{s}</option>)}
                </select>
              </Field>
              <Field label="District">
                <input type="text" value={form.district} onChange={e => set("district", e.target.value)}
                  placeholder="e.g. Ludhiana"
                  className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2.5 text-sm text-slate-200 placeholder-slate-500 focus:outline-none focus:border-blue-500 transition-colors" />
              </Field>
              <Field label="City / Area">
                <input type="text" value={form.city} onChange={e => set("city", e.target.value)}
                  placeholder="e.g. Civil Lines"
                  className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2.5 text-sm text-slate-200 placeholder-slate-500 focus:outline-none focus:border-blue-500 transition-colors" />
              </Field>
              <Field label="Date & Time" hint="When did the event occur?">
                <input type="datetime-local" value={form.reported_at} onChange={e => set("reported_at", e.target.value)}
                  className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2.5 text-sm text-slate-300 focus:outline-none focus:border-blue-500 transition-colors" />
              </Field>
            </div>
            <div className="grid grid-cols-2 gap-5">
              <Field label="Latitude" hint="Optional · improves map placement">
                <input type="number" step="0.0001" value={form.latitude} onChange={e => set("latitude", e.target.value)}
                  placeholder="e.g. 30.9009"
                  className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2.5 text-sm text-slate-200 placeholder-slate-500 focus:outline-none focus:border-blue-500 transition-colors" />
              </Field>
              <Field label="Longitude" hint="Optional · improves map placement">
                <input type="number" step="0.0001" value={form.longitude} onChange={e => set("longitude", e.target.value)}
                  placeholder="e.g. 75.8573"
                  className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2.5 text-sm text-slate-200 placeholder-slate-500 focus:outline-none focus:border-blue-500 transition-colors" />
              </Field>
            </div>
          </div>

          {/* Media */}
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-6">
            <h2 className="text-sm font-semibold text-slate-200 flex items-center gap-2 mb-4">
              <Upload className="w-4 h-4 text-slate-400" /> Photo Evidence (Optional)
            </h2>
            <label className="flex flex-col items-center justify-center w-full h-28 border-2 border-dashed border-slate-700 hover:border-blue-500 rounded-xl cursor-pointer transition-colors bg-slate-800/40">
              <input type="file" accept="image/*" className="hidden" onChange={e => setPhoto(e.target.files?.[0] ?? null)} />
              <Upload className="w-6 h-6 text-slate-500 mb-2" />
              <span className="text-xs text-slate-400">
                {photo ? photo.name : "Click to upload · JPG, PNG, WEBP · max 10MB"}
              </span>
            </label>
          </div>

          {/* Error */}
          {submitState === "error" && (
            <div className="flex items-center gap-2 bg-red-900/30 border border-red-700/50 text-red-300 text-sm px-4 py-3 rounded-lg">
              <AlertCircle className="w-4 h-4 shrink-0" /> {errorMsg}
            </div>
          )}

          {errorMsg && submitState === "idle" && (
            <div className="flex items-center gap-2 bg-yellow-900/30 border border-yellow-700/50 text-yellow-300 text-sm px-4 py-3 rounded-lg">
              <AlertCircle className="w-4 h-4 shrink-0" /> {errorMsg}
            </div>
          )}

          <button type="submit" disabled={submitState === "loading"}
            className="w-full bg-blue-600 hover:bg-blue-700 disabled:bg-blue-800 disabled:cursor-not-allowed text-white font-semibold py-3 rounded-xl transition-colors flex items-center justify-center gap-2">
            {submitState === "loading" ? <><Loader2 className="w-4 h-4 animate-spin" /> Submitting…</> : "Submit Weather Report"}
          </button>

          <p className="text-xs text-slate-500 text-center leading-relaxed">
            Reports are anonymous unless you sign in. We do not share personal details publicly.
            False or misleading reports are detected by our AI and flagged for review.
          </p>
        </form>
      </div>
    </div>
  );
}
