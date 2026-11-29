import Link from "next/link";
import {
  CloudRain,
  Wind,
  Thermometer,
  Eye,
  Shield,
  Cpu,
  MapPin,
  ArrowRight,
  Activity,
} from "lucide-react";

const features = [
  {
    icon: <CloudRain className="w-6 h-6 text-blue-400" />,
    title: "Multi-Source Ingestion",
    description:
      "Collects weather data from APIs, citizen reports, and IoT sensors through a Kafka-based streaming pipeline.",
  },
  {
    icon: <Cpu className="w-6 h-6 text-purple-400" />,
    title: "AI Event Classification",
    description:
      "Classifies reports into 7 weather categories using NLP and machine learning — not simple keyword matching.",
  },
  {
    icon: <Shield className="w-6 h-6 text-green-400" />,
    title: "Credibility Verification",
    description:
      "Assigns credibility scores using text analysis, location consistency, and cross-source validation.",
  },
  {
    icon: <Eye className="w-6 h-6 text-yellow-400" />,
    title: "Duplicate Detection",
    description:
      "Uses semantic embeddings and cosine similarity to identify and merge duplicate weather reports.",
  },
  {
    icon: <MapPin className="w-6 h-6 text-red-400" />,
    title: "India Weather Map",
    description:
      "Real-time interactive map with event markers, severity indicators, state/district filtering.",
  },
  {
    icon: <Activity className="w-6 h-6 text-cyan-400" />,
    title: "Real-time Alerts",
    description:
      "WebSocket-powered dashboard with instant notifications for high-risk weather events.",
  },
];

const categories = [
  { name: "Rainfall", color: "bg-blue-500", icon: "🌧️" },
  { name: "Thunderstorm", color: "bg-purple-500", icon: "⛈️" },
  { name: "Flood", color: "bg-cyan-600", icon: "🌊" },
  { name: "Heatwave", color: "bg-red-500", icon: "🌡️" },
  { name: "Fog", color: "bg-slate-500", icon: "🌫️" },
  { name: "Dust Storm", color: "bg-yellow-600", icon: "🌪️" },
  { name: "Strong Wind", color: "bg-teal-500", icon: "💨" },
];

export default function HomePage() {
  return (
    <div className="min-h-screen bg-slate-950">
      {/* Nav */}
      <nav className="fixed top-0 left-0 right-0 z-50 bg-slate-950/90 backdrop-blur border-b border-slate-800">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center">
              <CloudRain className="w-5 h-5 text-white" />
            </div>
            <span className="font-semibold text-slate-100 text-sm">
              NWIP<span className="text-slate-400 ml-1 font-normal">SIH26069</span>
            </span>
          </div>
          <div className="flex items-center gap-6">
            <Link href="/dashboard" className="text-slate-400 hover:text-slate-100 text-sm transition-colors">
              Dashboard
            </Link>
            <Link href="/map" className="text-slate-400 hover:text-slate-100 text-sm transition-colors">
              Live Map
            </Link>
            <Link href="/report" className="text-slate-400 hover:text-slate-100 text-sm transition-colors">
              Report
            </Link>
            <Link href="/admin" className="text-slate-400 hover:text-slate-100 text-sm transition-colors">
              Admin
            </Link>
            <Link href="/auth/login" className="btn-primary text-sm">
              Sign In
            </Link>
          </div>
        </div>
      </nav>

      {/* Hero */}
      <section className="pt-32 pb-20 px-4">
        <div className="max-w-4xl mx-auto text-center">
          <div className="inline-flex items-center gap-2 bg-blue-900/30 border border-blue-800 text-blue-300 px-3 py-1 rounded-full text-xs font-medium mb-6">
            <span className="w-1.5 h-1.5 bg-blue-400 rounded-full animate-pulse" />
            SIH26069 — Capstone Project
          </div>
          <h1 className="text-5xl sm:text-6xl font-bold text-white mb-6 leading-tight">
            National Weather
            <br />
            <span className="text-blue-400">Intelligence Platform</span>
          </h1>
          <p className="text-lg text-slate-400 max-w-2xl mx-auto mb-10">
            A centralized, AI-powered system that collects, verifies, and
            visualizes weather events across India — integrating citizen reports,
            IoT sensors, and external APIs through a Kafka streaming pipeline.
          </p>
          <div className="flex flex-col sm:flex-row gap-4 justify-center">
            <Link href="/dashboard" className="btn-primary flex items-center justify-center gap-2 py-3 px-6 text-base">
              View Live Dashboard <ArrowRight className="w-4 h-4" />
            </Link>
            <Link href="/report" className="btn-secondary flex items-center justify-center gap-2 py-3 px-6 text-base">
              Submit a Report
            </Link>
          </div>
        </div>
      </section>

      {/* Weather categories */}
      <section className="py-10 px-4 border-y border-slate-800 bg-slate-900/30">
        <div className="max-w-5xl mx-auto">
          <p className="text-center text-slate-500 text-xs font-medium uppercase tracking-widest mb-6">
            7 Classified Event Categories
          </p>
          <div className="flex flex-wrap justify-center gap-3">
            {categories.map((c) => (
              <div
                key={c.name}
                className="flex items-center gap-2 bg-slate-900 border border-slate-800 rounded-lg px-4 py-2"
              >
                <span>{c.icon}</span>
                <span className="text-slate-300 text-sm font-medium">{c.name}</span>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Features grid */}
      <section className="py-20 px-4">
        <div className="max-w-6xl mx-auto">
          <h2 className="text-3xl font-bold text-white text-center mb-4">
            Platform Capabilities
          </h2>
          <p className="text-slate-400 text-center mb-14 max-w-xl mx-auto">
            Built on a production-style architecture with real data processing,
            not a static mockup.
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {features.map((f) => (
              <div key={f.title} className="card hover:border-slate-700 transition-colors">
                <div className="mb-3">{f.icon}</div>
                <h3 className="text-white font-semibold mb-2">{f.title}</h3>
                <p className="text-slate-400 text-sm leading-relaxed">{f.description}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="py-16 px-4 bg-slate-900/50 border-t border-slate-800">
        <div className="max-w-2xl mx-auto text-center">
          <Thermometer className="w-10 h-10 text-blue-400 mx-auto mb-4" />
          <h2 className="text-2xl font-bold text-white mb-3">
            Witnessed a weather event?
          </h2>
          <p className="text-slate-400 mb-6 text-sm">
            Submit a citizen report and help build India&apos;s weather intelligence network.
            All reports are verified by our AI pipeline before publication.
          </p>
          <Link href="/report" className="btn-primary inline-flex items-center gap-2 py-3 px-8 text-base">
            Submit Weather Report <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      </section>

      {/* Footer */}
      <footer className="py-8 px-4 border-t border-slate-800">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-4">
          <span className="text-slate-500 text-sm">
            National Weather Intelligence Platform — SIH26069
          </span>
          <div className="flex gap-6">
            <Link href="/api/v1/docs" className="text-slate-500 hover:text-slate-300 text-sm transition-colors">
              API Docs
            </Link>
            <Link href="/docs/architecture" className="text-slate-500 hover:text-slate-300 text-sm transition-colors">
              Architecture
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
