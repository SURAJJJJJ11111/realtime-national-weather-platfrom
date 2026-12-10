"""
Fetch and process historical daily weather data (2015-2024) from the NASA POWER
REST API for the 15 Indian cities configured in NWIP, alongside matching
Open-Meteo Archive daily records for standardized cross-dataset comparison.

Official NASA POWER API:
  https://power.larc.nasa.gov/api/temporal/daily/point

Outputs:
  - Raw cached JSONs:
      experiments/data/raw/nasa_power/<city>.json
      experiments/data/raw/open_meteo/<city>.json
  - Standardized CSVs:
      experiments/data/nasa_power_dataset.csv
      experiments/data/open_meteo_dataset.csv
  - Per-city day-of-year climatology JSON:
      ai-engine/data/nasa_power_climatology.json
  - Dataset summary & data quality report:
      results/nasa_dataset_summary.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Optional

import numpy as np
import pandas as pd
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Exact 15 Indian cities configured in data-pipeline/producers/weather_api_producer.py
INDIA_CITIES = [
    {"city": "Mumbai", "state": "Maharashtra", "lat": 18.9647, "lon": 72.8258},
    {"city": "Delhi", "state": "Delhi", "lat": 28.6139, "lon": 77.2090},
    {"city": "Bangalore", "state": "Karnataka", "lat": 12.9716, "lon": 77.5946},
    {"city": "Hyderabad", "state": "Telangana", "lat": 17.3850, "lon": 78.4867},
    {"city": "Chennai", "state": "Tamil Nadu", "lat": 13.0827, "lon": 80.2707},
    {"city": "Kolkata", "state": "West Bengal", "lat": 22.5726, "lon": 88.3639},
    {"city": "Ahmedabad", "state": "Gujarat", "lat": 23.0225, "lon": 72.5714},
    {"city": "Pune", "state": "Maharashtra", "lat": 18.5204, "lon": 73.8567},
    {"city": "Jaipur", "state": "Rajasthan", "lat": 26.9124, "lon": 75.7873},
    {"city": "Ludhiana", "state": "Punjab", "lat": 30.9009, "lon": 75.8573},
    {"city": "Lucknow", "state": "Uttar Pradesh", "lat": 26.8467, "lon": 80.9462},
    {"city": "Bhopal", "state": "Madhya Pradesh", "lat": 23.2599, "lon": 77.4126},
    {"city": "Patna", "state": "Bihar", "lat": 25.5941, "lon": 85.1376},
    {"city": "Bhubaneswar", "state": "Odisha", "lat": 20.2961, "lon": 85.8245},
    {"city": "Guwahati", "state": "Assam", "lat": 26.1445, "lon": 91.7362},
]

NASA_POWER_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
NASA_PARAMS = ["T2M", "T2M_MAX", "T2M_MIN", "RH2M", "PRECTOTCORR", "WS10M", "PS"]
NASA_START = "20150101"
NASA_END = "20241231"
NASA_FILL_VALUE = -999.0

OPEN_METEO_URL = "https://archive-api.open-meteo.com/v1/archive"
OPEN_METEO_DAILY = [
    "temperature_2m_mean",
    "temperature_2m_max",
    "temperature_2m_min",
    "relative_humidity_2m_mean",
    "precipitation_sum",
    "wind_speed_10m_mean",
    "surface_pressure_mean",
]
OM_START = "2015-01-01"
OM_END = "2024-12-31"

RAW_NASA_DIR = os.path.join(ROOT, "experiments", "data", "raw", "nasa_power")
RAW_OM_DIR = os.path.join(ROOT, "experiments", "data", "raw", "open_meteo")
NASA_CSV_PATH = os.path.join(ROOT, "experiments", "data", "nasa_power_dataset.csv")
OM_CSV_PATH = os.path.join(ROOT, "experiments", "data", "open_meteo_dataset.csv")
NASA_CLIM_PATH = os.path.join(ROOT, "ai-engine", "data", "nasa_power_climatology.json")
HIST_COMP_PATH = os.path.join(ROOT, "ai-engine", "data", "historical_comparison.json")
SUMMARY_PATH = os.path.join(ROOT, "results", "nasa_dataset_summary.json")

STANDARD_COLUMNS = [
    "city",
    "state",
    "latitude",
    "longitude",
    "date",
    "timestamp",
    "source",
    "temp_mean_c",
    "temp_max_c",
    "temp_min_c",
    "humidity_pct",
    "precipitation_mm",
    "wind_speed_kmh",
    "surface_pressure_hpa",
    "collected_at",
    "api_parameters",
]


def _city_slug(city: str) -> str:
    return city.strip().lower().replace(" ", "_")


def _request_with_retry(
    url: str,
    params: dict[str, Any],
    label: str,
    max_attempts: int = 5,
    timeout: int = 60,
) -> dict[str, Any]:
    """Perform GET request with exponential backoff for rate limits and transient errors."""
    last_exc: Optional[Exception] = None
    for attempt in range(1, max_attempts + 1):
        try:
            resp = requests.get(url, params=params, timeout=timeout)
            if resp.status_code in (429, 500, 502, 503, 504):
                wait = min(30, 3 * (2 ** (attempt - 1)))
                print(f"  [{label}] HTTP {resp.status_code}, retrying in {wait}s (attempt {attempt}/{max_attempts})...")
                time.sleep(wait)
                continue
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as exc:
            last_exc = exc
            wait = min(30, 3 * (2 ** (attempt - 1)))
            print(f"  [{label}] Request error: {exc}. Retrying in {wait}s (attempt {attempt}/{max_attempts})...")
            time.sleep(wait)
    raise RuntimeError(f"Failed to fetch {label} after {max_attempts} attempts: {last_exc}")


def fetch_nasa_city(city_info: dict[str, Any], force: bool = False) -> dict[str, Any]:
    """Fetch or load cached raw NASA POWER JSON for one city."""
    os.makedirs(RAW_NASA_DIR, exist_ok=True)
    cache_path = os.path.join(RAW_NASA_DIR, f"{_city_slug(city_info['city'])}.json")
    if os.path.exists(cache_path) and not force:
        with open(cache_path, "r", encoding="utf-8") as f:
            return json.load(f)

    params = {
        "parameters": ",".join(NASA_PARAMS),
        "community": "RE",
        "longitude": city_info["lon"],
        "latitude": city_info["lat"],
        "start": NASA_START,
        "end": NASA_END,
        "format": "JSON",
    }
    print(f"Fetching NASA POWER 2015-2024 for {city_info['city']} ({city_info['lat']}, {city_info['lon']})...")
    payload = _request_with_retry(NASA_POWER_URL, params, f"NASA/{city_info['city']}")
    payload["_nwip_metadata"] = {
        "city": city_info["city"],
        "state": city_info["state"],
        "requested_lat": city_info["lat"],
        "requested_lon": city_info["lon"],
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "api_url": NASA_POWER_URL,
        "api_parameters": params,
    }
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(payload, f)
    time.sleep(0.5)
    return payload


def fetch_open_meteo_city(city_info: dict[str, Any], force: bool = False) -> dict[str, Any]:
    """Fetch or load cached raw Open-Meteo Archive JSON for one city."""
    os.makedirs(RAW_OM_DIR, exist_ok=True)
    cache_path = os.path.join(RAW_OM_DIR, f"{_city_slug(city_info['city'])}.json")
    if os.path.exists(cache_path) and not force:
        with open(cache_path, "r", encoding="utf-8") as f:
            return json.load(f)

    params = {
        "latitude": city_info["lat"],
        "longitude": city_info["lon"],
        "start_date": OM_START,
        "end_date": OM_END,
        "daily": ",".join(OPEN_METEO_DAILY),
        "timezone": "Asia/Kolkata",
    }
    print(f"Fetching Open-Meteo 2015-2024 for {city_info['city']} ({city_info['lat']}, {city_info['lon']})...")
    payload = _request_with_retry(OPEN_METEO_URL, params, f"Open-Meteo/{city_info['city']}")
    payload["_nwip_metadata"] = {
        "city": city_info["city"],
        "state": city_info["state"],
        "requested_lat": city_info["lat"],
        "requested_lon": city_info["lon"],
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "api_url": OPEN_METEO_URL,
        "api_parameters": params,
    }
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(payload, f)
    time.sleep(1.5)
    return payload


def _clean_nasa_val(val: Any) -> float:
    if val is None:
        return np.nan
    try:
        fval = float(val)
    except (TypeError, ValueError):
        return np.nan
    if fval <= NASA_FILL_VALUE + 1e-6 or np.isnan(fval):
        return np.nan
    return fval


def parse_nasa_payload(city_info: dict[str, Any], payload: dict[str, Any]) -> pd.DataFrame:
    """Parse raw NASA POWER JSON into standardized DataFrame rows."""
    param_data = payload.get("properties", {}).get("parameter", {})
    meta = payload.get("_nwip_metadata", {})
    collected_at = meta.get("collected_at") or datetime.now(timezone.utc).isoformat()
    api_params_str = ",".join(NASA_PARAMS)

    dates = sorted(param_data.get("T2M", {}).keys())
    rows = []
    for yyyymmdd in dates:
        iso_date = f"{yyyymmdd[:4]}-{yyyymmdd[4:6]}-{yyyymmdd[6:8]}"
        ws_ms = _clean_nasa_val(param_data.get("WS10M", {}).get(yyyymmdd))
        ps_kpa = _clean_nasa_val(param_data.get("PS", {}).get(yyyymmdd))
        rows.append(
            {
                "city": city_info["city"],
                "state": city_info["state"],
                "latitude": city_info["lat"],
                "longitude": city_info["lon"],
                "date": iso_date,
                "timestamp": f"{iso_date}T00:00:00Z",
                "source": "nasa_power",
                "temp_mean_c": _clean_nasa_val(param_data.get("T2M", {}).get(yyyymmdd)),
                "temp_max_c": _clean_nasa_val(param_data.get("T2M_MAX", {}).get(yyyymmdd)),
                "temp_min_c": _clean_nasa_val(param_data.get("T2M_MIN", {}).get(yyyymmdd)),
                "humidity_pct": _clean_nasa_val(param_data.get("RH2M", {}).get(yyyymmdd)),
                "precipitation_mm": _clean_nasa_val(param_data.get("PRECTOTCORR", {}).get(yyyymmdd)),
                "wind_speed_kmh": round(ws_ms * 3.6, 3) if not np.isnan(ws_ms) else np.nan,
                "surface_pressure_hpa": round(ps_kpa * 10.0, 3) if not np.isnan(ps_kpa) else np.nan,
                "collected_at": collected_at,
                "api_parameters": api_params_str,
            }
        )
    return pd.DataFrame(rows, columns=STANDARD_COLUMNS)


def parse_open_meteo_payload(city_info: dict[str, Any], payload: dict[str, Any]) -> pd.DataFrame:
    """Parse raw Open-Meteo JSON into standardized DataFrame rows."""
    daily = payload.get("daily", {})
    meta = payload.get("_nwip_metadata", {})
    collected_at = meta.get("collected_at") or datetime.now(timezone.utc).isoformat()
    api_params_str = ",".join(OPEN_METEO_DAILY)

    times = daily.get("time", [])
    rows = []
    for idx, iso_date in enumerate(times):
        def _val(key: str) -> float:
            arr = daily.get(key, [])
            v = arr[idx] if idx < len(arr) else None
            return float(v) if v is not None else np.nan

        rows.append(
            {
                "city": city_info["city"],
                "state": city_info["state"],
                "latitude": city_info["lat"],
                "longitude": city_info["lon"],
                "date": iso_date,
                "timestamp": f"{iso_date}T00:00:00Z",
                "source": "open_meteo",
                "temp_mean_c": _val("temperature_2m_mean"),
                "temp_max_c": _val("temperature_2m_max"),
                "temp_min_c": _val("temperature_2m_min"),
                "humidity_pct": _val("relative_humidity_2m_mean"),
                "precipitation_mm": _val("precipitation_sum"),
                "wind_speed_kmh": _val("wind_speed_10m_mean"),
                "surface_pressure_hpa": _val("surface_pressure_mean"),
                "collected_at": collected_at,
                "api_parameters": api_params_str,
            }
        )
    return pd.DataFrame(rows, columns=STANDARD_COLUMNS)


def clean_weather_dataframe(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """
    Deduplicate, validate physical ranges, and report missingness/quality metrics.
    """
    raw_rows = int(len(df))
    dups_removed = int(df.duplicated(subset=["city", "date"]).sum())
    df = df.drop_duplicates(subset=["city", "date"]).sort_values(["city", "date"]).reset_index(drop=True)

    numeric_cols = [
        "temp_mean_c",
        "temp_max_c",
        "temp_min_c",
        "humidity_pct",
        "precipitation_mm",
        "wind_speed_kmh",
        "surface_pressure_hpa",
    ]
    missing_before = {col: int(df[col].isna().sum()) for col in numeric_cols}

    # Physical range validation (clamp/nullify physically impossible values)
    range_violations = {
        "temp_mean_c": int(((df["temp_mean_c"] < -40) | (df["temp_mean_c"] > 60)).sum()),
        "humidity_pct": int(((df["humidity_pct"] < 0) | (df["humidity_pct"] > 100)).sum()),
        "precipitation_mm": int((df["precipitation_mm"] < 0).sum()),
        "wind_speed_kmh": int(((df["wind_speed_kmh"] < 0) | (df["wind_speed_kmh"] > 400)).sum()),
        "surface_pressure_hpa": int(((df["surface_pressure_hpa"] < 500) | (df["surface_pressure_hpa"] > 1100)).sum()),
    }

    df.loc[(df["temp_mean_c"] < -40) | (df["temp_mean_c"] > 60), "temp_mean_c"] = np.nan
    df.loc[(df["humidity_pct"] < 0) | (df["humidity_pct"] > 100), "humidity_pct"] = np.nan
    df.loc[df["precipitation_mm"] < 0, "precipitation_mm"] = np.nan
    df.loc[(df["wind_speed_kmh"] < 0) | (df["wind_speed_kmh"] > 400), "wind_speed_kmh"] = np.nan
    df.loc[(df["surface_pressure_hpa"] < 500) | (df["surface_pressure_hpa"] > 1100), "surface_pressure_hpa"] = np.nan

    # Drop rows where core temperature is missing
    cleaned = df.dropna(subset=["temp_mean_c", "temp_max_c", "temp_min_c"]).reset_index(drop=True)
    missing_after = {col: int(cleaned[col].isna().sum()) for col in numeric_cols}

    quality = {
        "raw_records": raw_rows,
        "duplicates_removed": dups_removed,
        "cleaned_records": int(len(cleaned)),
        "records_dropped_missing_temp": int(len(df) - len(cleaned)),
        "missing_values_before_cleaning": missing_before,
        "missing_values_after_cleaning": missing_after,
        "range_violations_nullified": range_violations,
        "cities_count": int(cleaned["city"].nunique()),
        "date_start": str(cleaned["date"].min()) if not cleaned.empty else None,
        "date_end": str(cleaned["date"].max()) if not cleaned.empty else None,
    }
    return cleaned, quality


def build_climatology_json(df: pd.DataFrame) -> dict[str, Any]:
    """Build per-city, day-of-year (1..366) climatology lookup dictionary."""
    climatology: dict[str, dict[str, dict[str, float | int]]] = {}
    dates = pd.to_datetime(df["date"])
    df = df.copy()
    df["doy"] = dates.dt.dayofyear.astype(str)

    for city, city_df in df.groupby("city"):
        city_out: dict[str, dict[str, float | int]] = {}
        for doy, grp in city_df.groupby("doy"):
            t_arr = grp["temp_mean_c"].dropna().to_numpy(dtype=float)
            t_min = grp["temp_min_c"].dropna().to_numpy(dtype=float)
            t_max = grp["temp_max_c"].dropna().to_numpy(dtype=float)
            h_arr = grp["humidity_pct"].dropna().to_numpy(dtype=float)
            p_arr = grp["precipitation_mm"].dropna().to_numpy(dtype=float)
            if len(t_arr) == 0:
                continue
            city_out[str(doy)] = {
                "mean": round(float(np.mean(t_arr)), 2),
                "std": round(float(np.std(t_arr)), 2),
                "min": round(float(np.min(t_min)) if len(t_min) else float(np.min(t_arr)), 2),
                "max": round(float(np.max(t_max)) if len(t_max) else float(np.max(t_arr)), 2),
                "humidity_mean": round(float(np.mean(h_arr)), 2) if len(h_arr) else 0.0,
                "humidity_std": round(float(np.std(h_arr)), 2) if len(h_arr) else 10.0,
                "precip_mean": round(float(np.mean(p_arr)), 2) if len(p_arr) else 0.0,
                "precip_p95": round(float(np.percentile(p_arr, 95)), 2) if len(p_arr) else 0.0,
                "n_years": int(len(t_arr)),
            }
        climatology[str(city)] = city_out
    return climatology


def compute_variable_stats(df: pd.DataFrame) -> dict[str, dict[str, float]]:
    cols = [
        "temp_mean_c",
        "temp_max_c",
        "temp_min_c",
        "humidity_pct",
        "precipitation_mm",
        "wind_speed_kmh",
        "surface_pressure_hpa",
    ]
    stats: dict[str, dict[str, float]] = {}
    for col in cols:
        s = df[col].dropna()
        stats[col] = {
            "count": int(len(s)),
            "mean": round(float(s.mean()), 4),
            "std": round(float(s.std()), 4),
            "min": round(float(s.min()), 4),
            "median": round(float(s.median()), 4),
            "max": round(float(s.max()), 4),
        }
    return stats


def compute_cross_source_agreement(nasa_df: pd.DataFrame, om_df: pd.DataFrame) -> dict[str, Any]:
    """Compare paired daily records between NASA POWER and Open-Meteo."""
    merged = pd.merge(
        nasa_df,
        om_df,
        on=["city", "date"],
        suffixes=("_nasa", "_om"),
        how="inner",
    )
    vars_to_compare = [
        "temp_mean_c",
        "temp_max_c",
        "temp_min_c",
        "humidity_pct",
        "precipitation_mm",
        "wind_speed_kmh",
        "surface_pressure_hpa",
    ]
    overall: dict[str, dict[str, float]] = {}
    for v in vars_to_compare:
        sub = merged[[f"{v}_nasa", f"{v}_om"]].dropna()
        if sub.empty:
            continue
        a = sub[f"{v}_nasa"].to_numpy(dtype=float)
        b = sub[f"{v}_om"].to_numpy(dtype=float)
        diff = a - b
        corr = float(np.corrcoef(a, b)[0, 1]) if np.std(a) > 0 and np.std(b) > 0 else 0.0
        overall[v] = {
            "n_paired": int(len(sub)),
            "pearson_r": round(corr, 4),
            "mae": round(float(np.mean(np.abs(diff))), 4),
            "rmse": round(float(np.sqrt(np.mean(diff ** 2))), 4),
            "bias_nasa_minus_om": round(float(np.mean(diff)), 4),
        }

    per_city: dict[str, dict[str, float]] = {}
    for city, c_df in merged.groupby("city"):
        sub = c_df[["temp_mean_c_nasa", "temp_mean_c_om", "humidity_pct_nasa", "humidity_pct_om", "precipitation_mm_nasa", "precipitation_mm_om"]].dropna()
        if sub.empty:
            continue
        t_diff = sub["temp_mean_c_nasa"] - sub["temp_mean_c_om"]
        t_corr = float(np.corrcoef(sub["temp_mean_c_nasa"], sub["temp_mean_c_om"])[0, 1])
        h_corr = float(np.corrcoef(sub["humidity_pct_nasa"], sub["humidity_pct_om"])[0, 1])
        p_corr = float(np.corrcoef(sub["precipitation_mm_nasa"], sub["precipitation_mm_om"])[0, 1])
        per_city[str(city)] = {
            "n_paired": int(len(sub)),
            "temp_pearson_r": round(t_corr, 4),
            "temp_mae_c": round(float(np.mean(np.abs(t_diff))), 4),
            "temp_bias_c": round(float(np.mean(t_diff)), 4),
            "humidity_pearson_r": round(h_corr, 4),
            "precip_pearson_r": round(p_corr, 4),
        }

    return {
        "paired_records": int(len(merged)),
        "overall_metrics": overall,
        "per_city_metrics": per_city,
    }


def build_historical_comparison_json(
    nasa_df: pd.DataFrame,
    om_df: pd.DataFrame,
    summary: dict[str, Any],
) -> dict[str, Any]:
    """Build compact pre-aggregated historical comparison JSON for FastAPI + Next.js."""
    month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    nasa_d = nasa_df.copy()
    om_d = om_df.copy()
    nasa_dt = pd.to_datetime(nasa_d["date"])
    om_dt = pd.to_datetime(om_d["date"])
    nasa_d["year"] = nasa_dt.dt.year
    nasa_d["month"] = nasa_dt.dt.month
    om_d["year"] = om_dt.dt.year
    om_d["month"] = om_dt.dt.month

    cities = [c["city"] for c in INDIA_CITIES]
    cross = summary.get("cross_source_comparison", {})
    by_city: dict[str, Any] = {}

    for city in cities:
        nc = nasa_d[nasa_d["city"] == city]
        oc = om_d[om_d["city"] == city]

        # 10-year monthly climatology
        n_mon = nc.groupby("month")[["temp_mean_c", "humidity_pct", "precipitation_mm"]].mean()
        o_mon = oc.groupby("month")[["temp_mean_c", "humidity_pct", "precipitation_mm"]].mean()
        monthly_clim = []
        for m in range(1, 13):
            monthly_clim.append({
                "month": m,
                "month_label": month_names[m - 1],
                "om_temp_mean_c": round(float(o_mon.loc[m, "temp_mean_c"]), 2) if m in o_mon.index else None,
                "nasa_temp_mean_c": round(float(n_mon.loc[m, "temp_mean_c"]), 2) if m in n_mon.index else None,
                "om_humidity_pct": round(float(o_mon.loc[m, "humidity_pct"]), 2) if m in o_mon.index else None,
                "nasa_humidity_pct": round(float(n_mon.loc[m, "humidity_pct"]), 2) if m in n_mon.index else None,
                "om_precipitation_mm": round(float(o_mon.loc[m, "precipitation_mm"]), 2) if m in o_mon.index else None,
                "nasa_precipitation_mm": round(float(n_mon.loc[m, "precipitation_mm"]), 2) if m in n_mon.index else None,
            })

        # Monthly by year
        monthly_by_year: dict[str, list[dict[str, Any]]] = {}
        for y in range(2015, 2025):
            ny = nc[nc["year"] == y].groupby("month")[["temp_mean_c", "humidity_pct", "precipitation_mm"]].mean()
            oy = oc[oc["year"] == y].groupby("month")[["temp_mean_c", "humidity_pct", "precipitation_mm"]].mean()
            rows_y = []
            for m in range(1, 13):
                rows_y.append({
                    "month": m,
                    "month_label": month_names[m - 1],
                    "om_temp_mean_c": round(float(oy.loc[m, "temp_mean_c"]), 2) if m in oy.index else None,
                    "nasa_temp_mean_c": round(float(ny.loc[m, "temp_mean_c"]), 2) if m in ny.index else None,
                    "om_humidity_pct": round(float(oy.loc[m, "humidity_pct"]), 2) if m in oy.index else None,
                    "nasa_humidity_pct": round(float(ny.loc[m, "humidity_pct"]), 2) if m in ny.index else None,
                    "om_precipitation_mm": round(float(oy.loc[m, "precipitation_mm"]), 2) if m in oy.index else None,
                    "nasa_precipitation_mm": round(float(ny.loc[m, "precipitation_mm"]), 2) if m in ny.index else None,
                })
            monthly_by_year[str(y)] = rows_y

        # Annual summary
        n_yr = nc.groupby("year")[["temp_mean_c", "humidity_pct", "precipitation_mm"]].mean()
        o_yr = oc.groupby("year")[["temp_mean_c", "humidity_pct", "precipitation_mm"]].mean()
        annual = []
        for y in range(2015, 2025):
            annual.append({
                "year": y,
                "om_temp_mean_c": round(float(o_yr.loc[y, "temp_mean_c"]), 2) if y in o_yr.index else None,
                "nasa_temp_mean_c": round(float(n_yr.loc[y, "temp_mean_c"]), 2) if y in n_yr.index else None,
                "om_humidity_pct": round(float(o_yr.loc[y, "humidity_pct"]), 2) if y in o_yr.index else None,
                "nasa_humidity_pct": round(float(n_yr.loc[y, "humidity_pct"]), 2) if y in n_yr.index else None,
                "om_precipitation_mm": round(float(o_yr.loc[y, "precipitation_mm"]), 2) if y in o_yr.index else None,
                "nasa_precipitation_mm": round(float(n_yr.loc[y, "precipitation_mm"]), 2) if y in n_yr.index else None,
            })

        by_city[city] = {
            "monthly_climatology": monthly_clim,
            "monthly_by_year": monthly_by_year,
            "annual_summary": annual,
            "cross_source_metrics": cross.get("per_city_metrics", {}).get(city, {}),
        }

    return {
        "generated_at": summary.get("generated_at"),
        "cities": cities,
        "sources": {
            "nasa_power": {
                "name": "NASA POWER Daily",
                "api_url": NASA_POWER_URL,
                "period": "2015-01-01 to 2024-12-31",
                "available": True,
                "record_count": int(len(nasa_df)),
                "collected_at": str(nasa_df["collected_at"].max()) if not nasa_df.empty else None,
            },
            "open_meteo": {
                "name": "Open-Meteo Archive",
                "api_url": OPEN_METEO_URL,
                "period": "2015-01-01 to 2024-12-31",
                "available": True,
                "record_count": int(len(om_df)),
                "collected_at": str(om_df["collected_at"].max()) if not om_df.empty else None,
            },
        },
        "overall_cross_source": cross.get("overall_metrics", {}),
        "by_city": by_city,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch NASA POWER & Open-Meteo 2015-2024 daily datasets")
    parser.add_argument("--force", action="store_true", help="Re-download raw JSONs even if cached")
    parser.add_argument("--skip-open-meteo", action="store_true", help="Skip Open-Meteo archive download")
    args = parser.parse_args()

    nasa_frames = []
    for city_info in INDIA_CITIES:
        payload = fetch_nasa_city(city_info, force=args.force)
        nasa_frames.append(parse_nasa_payload(city_info, payload))
    nasa_raw = pd.concat(nasa_frames, ignore_index=True)
    nasa_clean, nasa_quality = clean_weather_dataframe(nasa_raw)
    os.makedirs(os.path.dirname(NASA_CSV_PATH), exist_ok=True)
    nasa_clean.to_csv(NASA_CSV_PATH, index=False)
    print(f"Saved NASA POWER dataset: {len(nasa_clean)} rows -> {NASA_CSV_PATH}")

    nasa_clim = build_climatology_json(nasa_clean)
    os.makedirs(os.path.dirname(NASA_CLIM_PATH), exist_ok=True)
    with open(NASA_CLIM_PATH, "w", encoding="utf-8") as f:
        json.dump(nasa_clim, f, indent=2)
    print(f"Saved NASA POWER climatology for {len(nasa_clim)} cities -> {NASA_CLIM_PATH}")

    summary: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "period": {"start": OM_START, "end": OM_END},
        "cities": INDIA_CITIES,
        "nasa_power": {
            "api_url": NASA_POWER_URL,
            "parameters": NASA_PARAMS,
            "unit_conversions": {
                "WS10M": "m/s * 3.6 -> km/h",
                "PS": "kPa * 10.0 -> hPa",
            },
            "quality": nasa_quality,
            "statistics": compute_variable_stats(nasa_clean),
        },
    }

    if not args.skip_open_meteo:
        om_frames = []
        for city_info in INDIA_CITIES:
            payload = fetch_open_meteo_city(city_info, force=args.force)
            om_frames.append(parse_open_meteo_payload(city_info, payload))
        om_raw = pd.concat(om_frames, ignore_index=True)
        om_clean, om_quality = clean_weather_dataframe(om_raw)
        om_clean.to_csv(OM_CSV_PATH, index=False)
        print(f"Saved Open-Meteo dataset: {len(om_clean)} rows -> {OM_CSV_PATH}")

        summary["open_meteo"] = {
            "api_url": OPEN_METEO_URL,
            "parameters": OPEN_METEO_DAILY,
            "quality": om_quality,
            "statistics": compute_variable_stats(om_clean),
        }
        summary["cross_source_comparison"] = compute_cross_source_agreement(nasa_clean, om_clean)
        hist_comp = build_historical_comparison_json(nasa_clean, om_clean, summary)
        with open(HIST_COMP_PATH, "w", encoding="utf-8") as f:
            json.dump(hist_comp, f)
        print(f"Saved historical comparison JSON -> {HIST_COMP_PATH}")

    os.makedirs(os.path.dirname(SUMMARY_PATH), exist_ok=True)
    with open(SUMMARY_PATH, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(f"Saved dataset summary -> {SUMMARY_PATH}")


if __name__ == "__main__":
    main()
