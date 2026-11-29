"""
Experiment 4: Real ESP32 Station Evaluation
Outputs:
  - results/station_eval.json
  - results/figures/station_timeseries.png

Uses ONLY real ESP32 readings (stations.is_simulated = false).
Computes uptime, expected vs received messages, missing %, message delay,
and Bias, MAE, RMSE of temperature, humidity, pressure vs Open-Meteo/API readings.
"""
import json
import os
import sys
from datetime import datetime, timezone

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS_PATH = os.path.join(ROOT, "results", "station_eval.json")
FIG_PATH = os.path.join(ROOT, "results", "figures", "station_timeseries.png")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://nwip:nwip_secret@localhost:5432/nwip_db")
SAMPLING_INTERVAL_SEC = int(os.getenv("ESP32_INTERVAL_SEC", "60"))


def main():
    engine = create_engine(DATABASE_URL)
    with engine.connect() as conn:
        sr = pd.read_sql(
            text("""
                SELECT sr.station_id, sr.recorded_at, sr.created_at,
                       sr.temperature, sr.humidity, sr.pressure
                FROM sensor_readings sr
                JOIN stations s ON s.id = sr.station_id
                WHERE s.is_simulated = false
                ORDER BY sr.recorded_at ASC
            """),
            conn,
        )
        api = pd.read_sql(
            text("""
                SELECT recorded_at, temperature, humidity, pressure
                FROM weather_api_readings
                WHERE is_simulated = false
                ORDER BY recorded_at ASC
            """),
            conn,
        )

    if sr.empty:
        print(
            "ERROR: No real (is_simulated=false) ESP32 readings found in DB. "
            "Complete Phase 4 physical ESP32 logging first. Exiting without fabricating results.",
            file=sys.stderr,
        )
        sys.exit(2)

    sr["recorded_at"] = pd.to_datetime(sr["recorded_at"], utc=True)
    sr["created_at"] = pd.to_datetime(sr["created_at"], utc=True)
    span_sec = max((sr["recorded_at"].max() - sr["recorded_at"].min()).total_seconds(), SAMPLING_INTERVAL_SEC)
    expected = int(span_sec / SAMPLING_INTERVAL_SEC) + 1
    received = len(sr)
    missing_pct = round(max(0.0, (expected - received) / max(expected, 1) * 100.0), 2)
    uptime_pct = round(min(100.0, received / max(expected, 1) * 100.0), 2)

    delays = (sr["created_at"] - sr["recorded_at"]).dt.total_seconds()
    delay_stats = {
        "mean_sec": round(float(delays.mean()), 3),
        "p50_sec": round(float(delays.median()), 3),
        "p95_sec": round(float(delays.quantile(0.95)), 3),
    }

    vs_api = {}
    if not api.empty:
        api["recorded_at"] = pd.to_datetime(api["recorded_at"], utc=True)
        merged = pd.merge_asof(
            sr.sort_values("recorded_at"),
            api.sort_values("recorded_at"),
            on="recorded_at",
            suffixes=("_esp", "_api"),
            direction="nearest",
            tolerance=pd.Timedelta("1h"),
        )
        for col in ["temperature", "humidity", "pressure"]:
            sub = merged.dropna(subset=[f"{col}_esp", f"{col}_api"])
            if not sub.empty:
                diff = sub[f"{col}_esp"] - sub[f"{col}_api"]
                vs_api[col] = {
                    "n_pairs": int(len(sub)),
                    "bias": round(float(diff.mean()), 4),
                    "mae": round(float(diff.abs().mean()), 4),
                    "rmse": round(float(np.sqrt((diff ** 2).mean())), 4),
                }

        os.makedirs(os.path.dirname(FIG_PATH), exist_ok=True)
        fig, ax = plt.subplots(figsize=(10, 4))
        ax.plot(sr["recorded_at"], sr["temperature"], label="ESP32 (real)", linewidth=1.2)
        ax.plot(api["recorded_at"], api["temperature"], label="API / Open-Meteo", linewidth=1.2, alpha=0.8)
        ax.set_title("Real ESP32 vs API Temperature Time-Series")
        ax.set_xlabel("UTC Time")
        ax.set_ylabel("Temperature (°C)")
        ax.legend()
        fig.tight_layout()
        fig.savefig(FIG_PATH, dpi=150)
        plt.close(fig)

    output = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "expected_messages": expected,
        "received_messages": received,
        "uptime_pct": uptime_pct,
        "missing_pct": missing_pct,
        "message_delay": delay_stats,
        "vs_api": vs_api,
        "figure_path": FIG_PATH if os.path.exists(FIG_PATH) else None,
    }
    os.makedirs(os.path.dirname(RESULTS_PATH), exist_ok=True)
    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)
    print(f"Wrote {RESULTS_PATH}")


if __name__ == "__main__":
    main()
