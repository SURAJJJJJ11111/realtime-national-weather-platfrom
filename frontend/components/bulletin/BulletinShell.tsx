"use client";
import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LABELS,
  Lang,
  formatDateBulletin,
  formatTimeIST,
} from "@/lib/bulletin";

interface BulletinShellProps {
  children: React.ReactNode;
  issuedAt?: string | null;
  lang?: Lang;
  onLangChange?: (lang: Lang) => void;
}

export default function BulletinShell({
  children,
  issuedAt,
  lang: controlledLang,
  onLangChange,
}: BulletinShellProps) {
  const pathname = usePathname();
  const [internalLang, setInternalLang] = useState<Lang>("en");
  const [dark, setDark] = useState(false);
  const [mounted, setMounted] = useState(false);

  const lang = controlledLang ?? internalLang;

  useEffect(() => {
    setMounted(true);
    const savedTheme = localStorage.getItem("nwip_theme");
    if (savedTheme === "dark") {
      setDark(true);
      document.documentElement.classList.add("dark");
    } else {
      document.documentElement.classList.remove("dark");
    }
    const savedLang = localStorage.getItem("nwip_lang");
    if (savedLang === "hi" || savedLang === "en") {
      setInternalLang(savedLang);
      onLangChange?.(savedLang);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function toggleTheme() {
    const next = !dark;
    setDark(next);
    localStorage.setItem("nwip_theme", next ? "dark" : "light");
    document.documentElement.classList.toggle("dark", next);
  }

  function toggleLang() {
    const next: Lang = lang === "en" ? "hi" : "en";
    setInternalLang(next);
    localStorage.setItem("nwip_lang", next);
    onLangChange?.(next);
  }

  const t = LABELS[lang];
  const refIso = issuedAt ?? (mounted ? new Date().toISOString() : "2026-11-29T09:00:00Z");

  const navItems = [
    { href: "/", label: "Overview" },
    { href: "/events", label: t.navEvents },
    { href: "/alerts", label: t.navAlerts },
    { href: "/map", label: "Map" },
    { href: "/station", label: t.navStations },
    { href: "/predictions", label: t.navPredictions },
    { href: "/report", label: t.navReport },
    { href: "/admin", label: t.navAdmin },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <header className="sticky top-0 z-30 bg-white/95 dark:bg-slate-900/95 border-b border-slate-200 dark:border-slate-800">
        <div className="max-w-7xl mx-auto px-4 sm:px-6">
          <div className="h-16 flex items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <Link
                href="/"
                className="text-base sm:text-lg font-semibold tracking-tight text-slate-900 dark:text-white hover:text-[#1d4ed8] dark:hover:text-blue-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1d4ed8] focus-visible:ring-offset-2 rounded-md"
              >
                {t.title}
              </Link>
              <span className="hidden md:inline-flex items-center px-2 py-0.5 text-[11px] font-mono rounded-md bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400">
                {formatDateBulletin(refIso)} · {formatTimeIST(refIso)} IST
              </span>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={toggleLang}
                className="px-2.5 py-1 text-xs font-medium rounded-md border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1d4ed8]"
              >
                {lang === "en" ? "हिन्दी" : "EN"}
              </button>
              <button
                type="button"
                onClick={toggleTheme}
                className="px-2.5 py-1 text-xs font-medium rounded-md border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1d4ed8]"
              >
                {dark ? "Light" : "Dark"}
              </button>
            </div>
          </div>

          <nav aria-label="Primary" className="flex items-center gap-1 overflow-x-auto pb-2.5 -mx-1 px-1">
            {navItems.map((item) => {
              const active =
                item.href === "/"
                  ? pathname === "/"
                  : pathname.startsWith(item.href) ||
                    (item.href === "/events" && pathname === "/dashboard") ||
                    (item.href === "/station" && pathname === "/analytics");
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`px-3 py-1.5 text-sm font-medium rounded-md whitespace-nowrap transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1d4ed8] ${
                    active
                      ? "bg-[#1d4ed8] text-white"
                      : "text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800"
                  }`}
                >
                  {item.label}
                </Link>
              );
            })}
          </nav>
        </div>
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6 sm:py-8">
        {children}
      </main>

      <footer className="border-t border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-4 text-xs text-slate-500 dark:text-slate-400 flex flex-col sm:flex-row justify-between gap-2">
          <div>
            Public coordinates are rounded to 2 decimal places. Simulated stations are labelled{" "}
            <span className="font-mono font-medium">SIM</span> and excluded from real sensor metrics.
          </div>
          <div className="font-mono">National Weather Platform</div>
        </div>
      </footer>
    </div>
  );
}
