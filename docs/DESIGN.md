# National Weather Platform — Bulletin & Synoptic Chart Design System

## Concept
The interface translates a printed meteorological office bulletin and synoptic weather chart to the web. It is structured as an editorial observation record rather than a SaaS dashboard: typographic hierarchy, ruled tables, and geometric station/event glyphs replace cards, shadows, and UI chrome.

## Palette & Tokens (`frontend/app/globals.css`)
| Token | Light Paper | Dark Paper | Purpose |
|---|---|---|---|
| `--paper` | `#F2EEE3` | `#14130F` | Page background |
| `--paper-2` | `#E9E4D6` | `#1E1C16` | Table striping & secondary surface |
| `--ink` | `#1A1A17` | `#ECE7D8` | Primary text, headings, and rules |
| `--ink-2` | `#4A4A42` | `#B8B2A2` | Secondary metadata (WCAG AA on paper) |
| `--rule` | `#1A1A17` | `#ECE7D8` | `1px` dividers, `2px` section headers, double masthead rule |
| `--alert` | `#C8321B` | `#E25842` | Critical severity only |
| `--warn` | `#B7791F` | `#D49B38` | Warning / Watch accent |
| `--ok` | `#3F6B45` | `#659B6C` | Verified / active status |
| `--iso` | `#2B5C8A` | `#5E94C4` | **Strictly** isolines, chart traces, and map water |

## Typography (`next/font/google`, self-hosted)
- **Headings & Body:** `Source Serif 4` (`17px`, line-height `1.55`, optical sizing enabled; masthead `36px–52px`, tight `-0.02em` tracking).
- **Labels, Nav & Table Headers:** `Archivo Narrow` (`12px`, uppercase, `0.06em` tracking).
- **Readings, Coordinates, Timestamps & Shortcuts:** `IBM Plex Mono` (`tabular-nums`).
- **Devanagari Support:** `Noto Serif Devanagari` for the masthead `EN / हिन्दी` toggle.

## Synoptic Chart & Small Multiples
- **Map (`components/map/MapContent.tsx`):** Custom paper-tone India landmass (`#F2EEE3`) on `#DCE3E6` water with `#8A8676` borders and `4°` graticules. Events render as severity glyphs (`○` Watch, `△` Warning, `■` Critical). Stations render in station-model style (`●` with wind stem for real ESP32 stations, hollow `○` + `S` for simulated stations). Temperature isolines (`1px --iso`) are drawn only when real station temperatures exist.
- **Charts (`components/charts/TufteSmallMultiples.tsx`):** Stacked Tufte-style small multiples (Temperature, Relative Humidity, Sea-Level Pressure) sharing a time axis, with `1.25px --iso` traces, dotted reference lines, and direct mono min/max/latest annotations.

## Accessibility & Bans
- Zero `border-radius`, zero box shadows, zero gradients, zero icon libraries, zero emoji, zero animated counters.
- Keyboard-navigable controls with `2px solid var(--ink)` focus rings (`outline-offset: 2px`), `prefers-reduced-motion` support, and responsive mobile stacking (definition lists replacing wide tables).
