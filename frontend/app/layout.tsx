import type { Metadata } from "next";
import {
  Source_Serif_4,
  Archivo_Narrow,
  IBM_Plex_Mono,
  Noto_Serif_Devanagari,
} from "next/font/google";
import "./globals.css";

const sourceSerif = Source_Serif_4({
  subsets: ["latin"],
  weight: ["400", "600", "700"],
  variable: "--font-serif",
  display: "swap",
});

const archivoNarrow = Archivo_Narrow({
  subsets: ["latin"],
  weight: ["400", "600", "700"],
  variable: "--font-label",
  display: "swap",
});

const ibmPlexMono = IBM_Plex_Mono({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  variable: "--font-mono",
  display: "swap",
});

const notoDevanagari = Noto_Serif_Devanagari({
  subsets: ["devanagari"],
  weight: ["400", "600", "700"],
  variable: "--font-devanagari",
  display: "swap",
});

export const metadata: Metadata = {
  title: {
    default: "National Weather Platform — Synoptic Bulletin",
    template: "%s | National Weather Platform",
  },
  description:
    "National Weather Platform synoptic weather bulletin, station observations, and citizen reports.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html
      lang="en"
      className={`${sourceSerif.variable} ${archivoNarrow.variable} ${ibmPlexMono.variable} ${notoDevanagari.variable}`}
      suppressHydrationWarning
    >
      <body>{children}</body>
    </html>
  );
}
