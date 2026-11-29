"""
Fetch historical daily temperature data from the Open-Meteo Archive API
for major Indian cities and compute per-city / day-of-year climatology
(mean, std, min, max).

Output: ai-engine/data/climatology.json
"""
import json
import os
import time
from collections import defaultdict
from datetime import datetime
import numpy as np
import requests

CITIES = {
    "Delhi": (28.6139, 77.2090),
    "Mumbai": (19.0760, 72.8777),
    "Chennai": (13.0827, 80.2707),
    "Kolkata": (22.5726, 88.3639),
    "Bengaluru": (12.9716, 77.5946),
    "Hyderabad": (17.3850, 78.4867),
    "Ahmedabad": (23.0225, 72.5714),
    "Pune": (18.5204, 73.8567),
    "Jaipur": (26.9124, 75.7873),
    "Chandigarh": (30.7333, 76.7794),
}

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
START_DATE = "2015-01-01"
END_DATE = "2024-12-31"

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_PATH = os.path.join(ROOT, "ai-engine", "data", "climatology.json")


def fetch_city_climatology(city: str, lat: float, lon: float) -> dict:
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": START_DATE,
        "end_date": END_DATE,
        "daily": "temperature_2m_mean,temperature_2m_min,temperature_2m_max",
        "timezone": "Asia/Kolkata",
    }
    for attempt in range(4):
        resp = requests.get(ARCHIVE_URL, params=params, timeout=30)
        if resp.status_code == 429:
            wait = 5 * (attempt + 1)
            print(f"  Rate limited for {city}, waiting {wait}s...")
            time.sleep(wait)
            continue
        resp.raise_for_status()
        break
    else:
        resp.raise_for_status()
    daily = resp.json()["daily"]

    by_doy = defaultdict(lambda: {"means": [], "mins": [], "maxs": []})
    for date_str, t_mean, t_min, t_max in zip(
        daily["time"],
        daily["temperature_2m_mean"],
        daily["temperature_2m_min"],
        daily["temperature_2m_max"],
    ):
        if t_mean is None:
            continue
        doy = str(datetime.strptime(date_str, "%Y-%m-%d").timetuple().tm_yday)
        by_doy[doy]["means"].append(float(t_mean))
        if t_min is not None:
            by_doy[doy]["mins"].append(float(t_min))
        if t_max is not None:
            by_doy[doy]["maxs"].append(float(t_max))

    out = {}
    for doy, vals in by_doy.items():
        arr = np.asarray(vals["means"], dtype=float)
        out[doy] = {
            "mean": round(float(np.mean(arr)), 2),
            "std": round(float(np.std(arr)), 2),
            "min": round(float(np.min(vals["mins"])) if vals["mins"] else float(np.min(arr)), 2),
            "max": round(float(np.max(vals["maxs"])) if vals["maxs"] else float(np.max(arr)), 2),
            "n_years": int(len(arr)),
        }
    return out


def main():
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    climatology = {}
    for city, (lat, lon) in CITIES.items():
        print(f"Fetching Open-Meteo 2015-2024 climatology for {city}...")
        climatology[city] = fetch_city_climatology(city, lat, lon)
        time.sleep(2.0)

    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(climatology, f, indent=2)
    print(f"Saved climatology for {len(climatology)} cities to {OUT_PATH}")


if __name__ == "__main__":
    main()
