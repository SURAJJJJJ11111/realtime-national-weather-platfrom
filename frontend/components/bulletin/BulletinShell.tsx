"use client";
import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LABELS,
  Lang,
  bulletinNumber,
  formatDateBulletin,
  formatTimeIST,
  validUntilIST,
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
  const [theme, setTheme] = useState<"light" | "dark">("light");
  const [mounted, setMounted] = useState(false);

  const lang = controlledLang ?? internalLang;

  useEffect(() => {
    setMounted(true);
    const savedTheme = localStorage.getItem("nwip_paper_theme");
    if (savedTheme === "dark" || savedTheme === "light") {
      setTheme(savedTheme);
      document.documentElement.setAttribute("data-theme", savedTheme);
    }
    const savedLang = localStorage.getItem("nwip_lang");
    if (savedLang === "hi" || savedLang === "en") {
      setInternalLang(savedLang);
      onLangChange?.(savedLang);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function toggleTheme() {
    const next = theme === "light" ? "dark" : "light";
    setTheme(next);
    localStorage.setItem("nwip_paper_theme", next);
    document.documentElement.setAttribute("data-theme", next);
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
    { href: "/", label: t.navBulletin },
    { href: "/events", label: t.navEvents },
    { href: "/alerts", label: t.navAlerts },
    { href: "/map", label: t.navMap },
    { href: "/station", label: t.navStations },
    { href: "/report", label: t.navReport },
    { href: "/admin", label: t.navAdmin },
  ];

  return (
    <div className="min-h-screen bg-[var(--paper)] text-[var(--ink)]">
      <div className="max-w-[1240px] mx-auto px-4 sm:px-6 py-4">
        {/* Masthead */}
        <header>
          <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-3 pb-3">
            <div>
              <p className="font-label text-[var(--ink-2)] mb-1">{t.subtitle}</p>
              <Link
                href="/"
                className="no-underline hover:underline block font-serif font-bold tracking-[-0.02em] leading-[1.05] text-[36px] sm:text-[46px] lg:text-[52px]"
              >
                {t.title}
              </Link>
            </div>

            <div className="flex flex-col sm:items-end gap-1.5 text-sm">
              <div className="flex flex-wrap items-center gap-x-4 gap-y-1 font-mono-tabular text-xs text-[var(--ink)]">
                <span className="font-label font-semibold">{bulletinNumber(refIso)}</span>
                <span>{formatDateBulletin(refIso)}</span>
                <span>
                  {t.issued} {formatTimeIST(refIso)} IST / {t.validUntil} {validUntilIST(refIso, 6)} IST
                </span>
              </div>
              <div className="flex items-center gap-3 font-label text-[var(--ink-2)]">
                <button
                  type="button"
                  onClick={toggleLang}
                  className="underline bg-transparent border-0 p-0 cursor-pointer text-[var(--ink)] font-label"
                  aria-label="Toggle Hindi or English"
                >
                  {lang === "en" ? "हिन्दी" : "English"}
                </button>
                <span aria-hidden="true">|</span>
                <button
                  type="button"
                  onClick={toggleTheme}
                  className="underline bg-transparent border-0 p-0 cursor-pointer text-[var(--ink)] font-label"
                  aria-label="Toggle light or dark paper"
                >
                  {theme === "light" ? "Dark Paper" : "Light Paper"}
                </button>
              </div>
            </div>
          </div>

          {/* Double rule under masthead */}
          <div className="double-rule" aria-hidden="true" />

          {/* Thin nav row separated by vertical rules */}
          <nav
            aria-label="Primary"
            className="py-2 border-b border-[var(--rule)] flex flex-wrap items-center gap-y-1"
          >
            {navItems.map((item, idx) => {
              const active =
                item.href === "/"
                  ? pathname === "/"
                  : pathname.startsWith(item.href) ||
                    (item.href === "/events" && pathname === "/dashboard") ||
                    (item.href === "/station" && pathname === "/analytics");
              return (
                <React.Fragment key={item.href}>
                  {idx > 0 && (
                    <span
                      aria-hidden="true"
                      className="mx-2.5 text-[var(--rule-muted)] select-none"
                    >
                      |
                    </span>
                  )}
                  <Link
                    href={item.href}
                    className={`font-label py-0.5 ${
                      active
                        ? "font-bold underline decoration-2 text-[var(--ink)]"
                        : "text-[var(--ink-2)] hover:text-[var(--ink)]"
                    }`}
                  >
                    {item.label}
                  </Link>
                </React.Fragment>
              );
            })}
          </nav>
        </header>

        <main className="py-6">{children}</main>

        {/* Bulletin Footer */}
        <footer className="mt-10 pt-4 border-t-2 border-[var(--rule)] text-xs text-[var(--ink-2)] flex flex-col sm:flex-row justify-between gap-2">
          <div>
            <span className="font-label mr-2">NOTES:</span>
            <sup>1</sup> Public coordinates rounded to 2 decimal places for privacy.
            {" "}
            <sup>2</sup> Simulated stations marked hollow with &ldquo;S&rdquo; and excluded from real sensor metrics.
          </div>
          <div className="font-mono-tabular">
            NWIP SYNOPTIC RECORD
          </div>
        </footer>
      </div>
    </div>
  );
}
