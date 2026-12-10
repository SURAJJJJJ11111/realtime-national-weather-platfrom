export type Lang = "en" | "hi";

export const LABELS: Record<Lang, Record<string, string>> = {
  en: {
    title: "National Weather Platform",
    subtitle: "Synoptic Weather Bulletin & Observation Record",
    navBulletin: "Bulletin",
    navEvents: "Events",
    navAlerts: "Alerts",
    navMap: "Synoptic Map",
    navStations: "Stations",
    navPredictions: "ML Predictions",
    navReport: "Submit Report",
    navAdmin: "Moderation",
    issued: "Issued",
    validUntil: "Valid until",
    updating: "Updating...",
    summary: "Summary",
    stations: "Stations",
    noEvents: "No active events for this area as of",
  },
  hi: {
    title: "राष्ट्रीय मौसम मंच",
    subtitle: "राष्ट्रीय मौसम बुलेटिन एवं प्रेक्षण अभिलेख",
    navBulletin: "बुलेटिन",
    navEvents: "घटनाएँ",
    navAlerts: "चेतावनियाँ",
    navMap: "मानचित्र",
    navStations: "मौसम केंद्र",
    navPredictions: "ML पूर्वानुमान",
    navReport: "रिपोर्ट भेजें",
    navAdmin: "समीक्षा",
    issued: "जारी",
    validUntil: "मान्य",
    updating: "अद्यतन हो रहा है...",
    summary: "सारांश",
    stations: "मौसम केंद्र",
    noEvents: "इस क्षेत्र के लिए कोई सक्रिय घटना नहीं",
  },
};

export function toISTDate(iso?: string | null): Date {
  return iso ? new Date(iso) : new Date();
}

export function formatTimeIST(iso?: string | null): string {
  const d = toISTDate(iso);
  return d.toLocaleTimeString("en-IN", {
    timeZone: "Asia/Kolkata",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

export function formatDateBulletin(iso?: string | null): string {
  const d = toISTDate(iso);
  return d.toLocaleDateString("en-GB", {
    timeZone: "Asia/Kolkata",
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

export function bulletinNumber(iso?: string | null): string {
  const d = toISTDate(iso);
  const parts = d
    .toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" })
    .split("-");
  return `NO. ${parts[0]}-${parts[1]}${parts[2]}`;
}

export function validUntilIST(iso?: string | null, hours = 6): string {
  const d = new Date(toISTDate(iso).getTime() + hours * 3600 * 1000);
  return d.toLocaleTimeString("en-IN", {
    timeZone: "Asia/Kolkata",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

export function formatAge(iso?: string | null): string {
  if (!iso) return "—";
  const mins = Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 60000));
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 48) return `${hrs}h ${mins % 60}m ago`;
  return `${Math.floor(hrs / 24)}d ago`;
}

export function severityWord(sev: number): "Watch" | "Warning" | "Critical" {
  if (sev >= 4) return "Critical";
  if (sev === 3) return "Warning";
  return "Watch";
}

export function severityClass(sev: number): string {
  if (sev >= 4) return "text-[var(--alert)] font-semibold";
  if (sev === 3) return "text-[var(--warn)] font-semibold";
  return "text-[var(--ink-2)]";
}
