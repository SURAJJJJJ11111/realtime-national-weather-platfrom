"""
Arduino USB Serial -> NWIP Live Hardware Bridge

Reads live sensor output from a connected Arduino board over USB Serial (e.g. COM5)
and streams readings to the NWIP backend (`POST /api/v1/stations/data`) as a real
hardware station (`is_simulated = false`).

Supports:
  1. Multi-line text output:
       WEATHER STATION
       ----------------
       Temperature: 21.70 °C
       Humidity: 72.30 %
       ----------------
  2. JSON lines:
       {"temperature": 21.7, "humidity": 72.3, "pressure": 1012.5}

Usage:
  python scripts/arduino_serial_bridge.py
  python scripts/arduino_serial_bridge.py --port COM5 --baud 9600 --city Ludhiana --state Punjab --lat 30.9009 --lon 75.8573
"""
from __future__ import annotations

import argparse
import json
import re
import time
from datetime import datetime, timezone
from typing import Optional

import requests
import serial
import serial.tools.list_ports

TEMP_RE = re.compile(r"temp(?:erature)?\s*[:=]\s*(-?\d+(?:\.\d+)?)", re.IGNORECASE)
HUM_RE = re.compile(r"hum(?:idity)?\s*[:=]\s*(-?\d+(?:\.\d+)?)", re.IGNORECASE)
PRES_RE = re.compile(r"pres(?:sure)?\s*[:=]\s*(-?\d+(?:\.\d+)?)", re.IGNORECASE)
RAIN_RE = re.compile(r"rain(?:_mm)?\s*[:=]\s*(-?\d+(?:\.\d+)?|true|false|yes|no)", re.IGNORECASE)


def find_arduino_port() -> Optional[str]:
    ports = list(serial.tools.list_ports.comports())
    for p in ports:
        desc = f"{p.description} {p.hwid}".lower()
        if any(k in desc for k in ("usb serial", "ftdi", "arduino", "ch340", "cp210", "acm")):
            return p.device
    return ports[0].device if ports else None


def register_station(api_base: str, args: argparse.Namespace) -> None:
    payload = {
        "id": args.station_id,
        "name": args.name,
        "state": args.state,
        "city": args.city,
        "district": args.city,
        "latitude": args.lat,
        "longitude": args.lon,
        "is_simulated": False,
    }
    resp = requests.post(f"{api_base}/api/v1/stations/register", json=payload, timeout=10)
    resp.raise_for_status()
    print(f"[Arduino Bridge] Registered hardware station {args.station_id} ({args.city}, {args.state}) -> {resp.json()}")


def post_reading(
    api_base: str,
    station_id: str,
    temp: Optional[float],
    hum: Optional[float],
    pres: Optional[float],
    rain_mm: Optional[float],
) -> None:
    payload = {
        "station_id": station_id,
        "temperature": temp,
        "humidity": hum,
        "pressure": pres,
        "rain": bool(rain_mm and rain_mm > 0) if rain_mm is not None else None,
        "rain_mm": rain_mm,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    resp = requests.post(f"{api_base}/api/v1/stations/data", json=payload, timeout=10)
    resp.raise_for_status()
    print(f"[Arduino Bridge] Sent reading -> temp={temp}°C hum={hum}% pres={pres}hPa (id={resp.json().get('reading_id')})")


def main() -> None:
    parser = argparse.ArgumentParser(description="Stream live Arduino USB Serial telemetry to NWIP")
    parser.add_argument("--port", default=None, help="Serial COM port (auto-detected if omitted)")
    parser.add_argument("--baud", type=int, default=9600, help="Serial baud rate (default 9600)")
    parser.add_argument("--api", default="http://localhost:8000", help="Backend API base URL")
    parser.add_argument("--station-id", default="ARDUINO_01", help="Hardware station ID")
    parser.add_argument("--name", default="Arduino Hardware Station", help="Station display name")
    parser.add_argument("--city", default="Ludhiana", help="City name")
    parser.add_argument("--state", default="Punjab", help="State name")
    parser.add_argument("--lat", type=float, default=30.9009, help="Latitude")
    parser.add_argument("--lon", type=float, default=75.8573, help="Longitude")
    parser.add_argument("--interval", type=float, default=5.0, help="Minimum seconds between API posts")
    args = parser.parse_args()

    port = args.port or find_arduino_port()
    if not port:
        raise RuntimeError("No USB Serial / Arduino COM port found.")

    register_station(args.api, args)
    print(f"[Arduino Bridge] Listening on {port} @ {args.baud} baud...")

    buf: dict[str, Optional[float]] = {"temp": None, "hum": None, "pres": None, "rain_mm": None}
    last_sent = 0.0

    while True:
        try:
            with serial.Serial(port, args.baud, timeout=2) as ser:
                time.sleep(1.5)
                while True:
                    raw = ser.readline().decode("utf-8", errors="ignore").strip()
                    if not raw:
                        continue

                    # 1. Try JSON line
                    if raw.startswith("{") and raw.endswith("}"):
                        try:
                            d = json.loads(raw)
                            buf["temp"] = d.get("temperature", d.get("temp"))
                            buf["hum"] = d.get("humidity", d.get("hum"))
                            buf["pres"] = d.get("pressure", d.get("pres"))
                            buf["rain_mm"] = d.get("rain_mm")
                        except json.JSONDecodeError:
                            pass
                    else:
                        # 2. Parse key-value text lines
                        m_t = TEMP_RE.search(raw)
                        if m_t:
                            buf["temp"] = float(m_t.group(1))
                        m_h = HUM_RE.search(raw)
                        if m_h:
                            buf["hum"] = float(m_h.group(1))
                        m_p = PRES_RE.search(raw)
                        if m_p:
                            buf["pres"] = float(m_p.group(1))
                        m_r = RAIN_RE.search(raw)
                        if m_r:
                            v = m_r.group(1).lower()
                            buf["rain_mm"] = 1.0 if v in ("true", "yes") else (0.0 if v in ("false", "no") else float(v))

                    now = time.time()
                    if (buf["temp"] is not None or buf["hum"] is not None) and (now - last_sent >= args.interval):
                        # Only flush once we have both temp and hum if it's a multi-line block
                        if buf["temp"] is not None and buf["hum"] is not None:
                            try:
                                post_reading(
                                    args.api,
                                    args.station_id,
                                    buf["temp"],
                                    buf["hum"],
                                    buf["pres"],
                                    buf["rain_mm"],
                                )
                                last_sent = now
                                buf = {"temp": None, "hum": None, "pres": None, "rain_mm": None}
                            except Exception as exc:
                                print(f"[Arduino Bridge] Post failed: {exc}")
        except serial.SerialException as exc:
            print(f"[Arduino Bridge] Serial disconnected ({exc}), retrying in 3s...")
            time.sleep(3)


if __name__ == "__main__":
    main()
