"""
Open-Meteo Hourly Forecast + Multi-Horizon Risk & Hazard Forecasting Service.

Clearly separates:
  1. Current-Condition Classification Confidence (risk-gb-v1 on live OWM/Arduino)
  2. Forecast-Based Projected Risk Score (risk-gb-v1 on Open-Meteo hourly forecast)
  3. Calibrated Future Hazard Probabilities (hazard-cal-v1 trained on 2015-2024 outcomes)
"""
from __future__ import annotations

import logging
import os
import sys
import time
from datetime import datetime, timezone
from typing import Any, Optional

import httpx

_HERE = os.path.dirname(os.path.abspath(__file__))
_AI_ENGINE_PATH = os.path.abspath(os.path.join(_HERE, "..", "..", "..", "ai-engine"))
if _AI_ENGINE_PATH not in sys.path:
    sys.path.insert(0, _AI_ENGINE_PATH)

logger = logging.getLogger(__name__)

# 30-minute in-memory TTL cache keyed by (round(lat, 2), round(lon, 2))
_FORECAST_CACHE: dict[tuple[float, float], tuple[float, dict[str, Any]]] = {}
_CACHE_TTL_SEC = 1800

_HORIZON_OFFSETS = [6, 12, 24, 48, 72]


def _safe_float(val: Any, default: float, lo: float, hi: float) -> float:
    try:
        if val is None:
            return default
        f = float(val)
        if f != f:  # NaN check
            return default
        return max(lo, min(hi, f))
    except (TypeError, ValueError):
        return default


def get_location_climatology(city: Optional[str]) -> dict[str, Any]:
    """Return location-specific NASA POWER + Open-Meteo DOY climatology if available."""
    if city:
        try:
            from verification.climatology import (
                get_city_doy_climatology,
                get_nasa_city_doy_climatology,
            )

            om = get_city_doy_climatology(city)
            nasa = get_nasa_city_doy_climatology(city)
            if om or nasa:
                means = [x["mean"] for x in (om, nasa) if x and x.get("mean") is not None]
                mins = [x["min"] for x in (om, nasa) if x and x.get("min") is not None]
                maxs = [x["max"] for x in (om, nasa) if x and x.get("max") is not None]
                return {
                    "matched_city": city,
                    "is_verified_local": True,
                    "baseline_source": "NASA POWER + Open-Meteo (2015–2024 DOY)",
                    "mean_c": round(sum(means) / len(means), 2) if means else None,
                    "min_c": round(min(mins), 2) if mins else None,
                    "max_c": round(max(maxs), 2) if maxs else None,
                    "om_mean_c": round(om["mean"], 2) if om and om.get("mean") is not None else None,
                    "nasa_mean_c": round(nasa["mean"], 2) if nasa and nasa.get("mean") is not None else None,
                }
        except Exception as exc:
            logger.warning("Climatology lookup failed for %s: %s", city, exc)

    return {
        "matched_city": None,
        "is_verified_local": False,
        "baseline_source": "Unavailable (outside 15-city 2015–2024 archive)",
        "mean_c": None,
        "min_c": None,
        "max_c": None,
        "om_mean_c": None,
        "nasa_mean_c": None,
    }


def fetch_open_meteo_hourly(lat: float, lon: float) -> dict[str, Any]:
    """Fetch 4-day hourly forecast from Open-Meteo with 30-min cache & unit validation."""
    key = (round(float(lat), 2), round(float(lon), 2))
    now = time.time()
    cached = _FORECAST_CACHE.get(key)
    if cached and (now - cached[0]) < _CACHE_TTL_SEC:
        return cached[1]

    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": key[0],
        "longitude": key[1],
        "hourly": "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m,surface_pressure",
        "wind_speed_unit": "kmh",
        "forecast_days": 4,
        "timezone": "UTC",
    }
    with httpx.Client(timeout=12.0) as client:
        resp = client.get(url, params=params)
        resp.raise_for_status()
        payload = resp.json()

    _FORECAST_CACHE[key] = (now, payload)
    return payload


def explain_current_risk(
    risk_level: str,
    temp_c: float,
    humidity_pct: float,
    precip_mm: float,
    wind_kmh: float,
    clim_mean_c: Optional[float] = None,
) -> str:
    reasons: list[str] = []
    anom_txt = f", {temp_c - clim_mean_c:+.1f} °C vs local DOY baseline" if clim_mean_c is not None else ""
    if temp_c >= 36.0:
        reasons.append(f"elevated heat ({temp_c:.1f} °C{anom_txt})")
    elif temp_c <= 10.0:
        reasons.append(f"low temperature ({temp_c:.1f} °C{anom_txt})")
    if precip_mm >= 15.0:
        reasons.append(f"heavy precipitation ({precip_mm:.1f} mm)")
    if wind_kmh >= 25.0:
        reasons.append(f"strong winds ({wind_kmh:.1f} km/h)")
    if humidity_pct >= 85.0 and temp_c >= 30.0:
        reasons.append(f"high heat-humidity stress ({humidity_pct:.0f}% RH)")

    if not reasons:
        if risk_level == "low":
            return f"Conditions within normal synoptic range ({temp_c:.1f} °C, {humidity_pct:.0f}% RH)."
        return f"Combined thermal-moisture profile ({temp_c:.1f} °C, {humidity_pct:.0f}% RH, {wind_kmh:.1f} km/h)."
    return "Driven by " + ", ".join(reasons) + "."


def build_forecast_risk_analysis(
    lat: float,
    lon: float,
    city: Optional[str],
    state: Optional[str],
    name: str,
    source_type: str,
    current_temp: float,
    current_humidity: float,
    current_precip: float,
    current_wind: float,
    current_pressure: float,
) -> dict[str, Any]:
    from risk_prediction.forecaster import HazardForecaster
    from risk_prediction.predictor import WeatherRiskPredictor

    risk_clf = WeatherRiskPredictor()
    hazard_fc = HazardForecaster()

    clim = get_location_climatology(city)
    verified_clim_mean: Optional[float] = clim["mean_c"] if clim.get("is_verified_local") else None
    doy = datetime.now(timezone.utc).timetuple().tm_yday

    # 1. Current-condition snapshot classification (uses training-consistent 25.5 C reference)
    cur_pred = risk_clf.predict(
        temperature_c=current_temp,
        humidity_pct=current_humidity,
        precipitation_mm=current_precip,
        wind_speed_kmh=current_wind,
        surface_pressure_hpa=current_pressure,
        climatology_mean_c=None,
    )
    current_classification = {
        "risk_level": cur_pred["risk_level"],
        "confidence": cur_pred["confidence"],
        "probabilities": cur_pred["probabilities"],
        "model_version": cur_pred["model_version"],
        "explanation": explain_current_risk(
            cur_pred["risk_level"],
            current_temp,
            current_humidity,
            current_precip,
            current_wind,
            verified_clim_mean,
        ),
    }

    # 2. Fetch Open-Meteo hourly forecast
    om_raw = fetch_open_meteo_hourly(lat, lon)
    hourly = om_raw.get("hourly", {})
    times: list[str] = hourly.get("time", [])
    temps: list[Any] = hourly.get("temperature_2m", [])
    hums: list[Any] = hourly.get("relative_humidity_2m", [])
    precips: list[Any] = hourly.get("precipitation", [])
    winds: list[Any] = hourly.get("wind_speed_10m", [])
    pressures: list[Any] = hourly.get("surface_pressure", [])

    # Find index closest to now (UTC)
    now_utc = datetime.now(timezone.utc)
    start_idx = 0
    for i, ts in enumerate(times):
        try:
            dt = datetime.fromisoformat(ts).replace(tzinfo=timezone.utc)
            if dt >= now_utc:
                start_idx = i
                break
        except ValueError:
            continue

    # Calibrated hazard probabilities from current conditions for +24h, +48h, +72h
    cal_by_day = {
        1: hazard_fc.predict_hazards(
            horizon_days=1,
            temp_mean_c=current_temp,
            humidity_pct=current_humidity,
            precipitation_mm=current_precip,
            wind_speed_kmh=current_wind,
            surface_pressure_hpa=current_pressure,
            doy=doy,
            climatology_mean_c=verified_clim_mean,
        ),
        2: hazard_fc.predict_hazards(
            horizon_days=2,
            temp_mean_c=current_temp,
            humidity_pct=current_humidity,
            precipitation_mm=current_precip,
            wind_speed_kmh=current_wind,
            surface_pressure_hpa=current_pressure,
            doy=doy,
            climatology_mean_c=verified_clim_mean,
        ),
        3: hazard_fc.predict_hazards(
            horizon_days=3,
            temp_mean_c=current_temp,
            humidity_pct=current_humidity,
            precipitation_mm=current_precip,
            wind_speed_kmh=current_wind,
            surface_pressure_hpa=current_pressure,
            doy=doy,
            climatology_mean_c=verified_clim_mean,
        ),
    }

    hourly_series: list[dict[str, Any]] = []
    risk_rank = {"low": 0, "moderate": 1, "high": 2}
    cur_rank = risk_rank.get(cur_pred["risk_level"], 0)
    first_escalation: Optional[dict[str, Any]] = None
    peak_risk_point: Optional[dict[str, Any]] = None

    max_hours = min(73, len(times) - start_idx)
    for offset in range(max_hours):
        idx = start_idx + offset
        t_val = _safe_float(temps[idx] if idx < len(temps) else None, current_temp, -40.0, 60.0)
        h_val = _safe_float(hums[idx] if idx < len(hums) else None, current_humidity, 0.0, 100.0)
        p_1h = _safe_float(precips[idx] if idx < len(precips) else None, 0.0, 0.0, 300.0)
        # Rolling 24h precipitation sum for daily-scale model compatibility
        win_start = max(start_idx, idx - 23)
        p_24h = sum(
            _safe_float(precips[j] if j < len(precips) else None, 0.0, 0.0, 300.0)
            for j in range(win_start, idx + 1)
        )
        w_val = _safe_float(winds[idx] if idx < len(winds) else None, current_wind, 0.0, 250.0)
        pres_val = _safe_float(pressures[idx] if idx < len(pressures) else None, current_pressure, 500.0, 1100.0)

        proj = risk_clf.predict(
            temperature_c=t_val,
            humidity_pct=h_val,
            precipitation_mm=p_24h,
            wind_speed_kmh=w_val,
            surface_pressure_hpa=pres_val,
            climatology_mean_c=None,
        )
        proj_score = round(
            proj["probabilities"].get("high", 0.0) * 100.0
            + proj["probabilities"].get("moderate", 0.0) * 50.0,
            1,
        )

        h_day = 1 if offset <= 24 else (2 if offset <= 48 else 3)
        ts_iso = f"{times[idx]}:00+00:00" if idx < len(times) and len(times[idx]) == 16 else (times[idx] if idx < len(times) else now_utc.isoformat())

        point = {
            "offset_hours": offset,
            "timestamp": ts_iso,
            "temperature_c": round(t_val, 1),
            "humidity_pct": round(h_val, 0),
            "precip_1h_mm": round(p_1h, 2),
            "precip_24h_mm": round(p_24h, 1),
            "wind_speed_kmh": round(w_val, 1),
            "pressure_hpa": round(pres_val, 1),
            "projected_risk_level": proj["risk_level"],
            "projected_risk_score": proj_score,
            "projected_probabilities": proj["probabilities"],
            "calibrated_hazards": cal_by_day[h_day],
        }
        hourly_series.append(point)

        pt_rank = risk_rank.get(proj["risk_level"], 0)
        if offset > 0 and pt_rank > cur_rank and first_escalation is None:
            first_escalation = point
        if peak_risk_point is None or proj_score > peak_risk_point["projected_risk_score"]:
            peak_risk_point = point

    horizons = []
    for h_off in _HORIZON_OFFSETS:
        match = next((p for p in hourly_series if p["offset_hours"] == h_off), None)
        if match is None and hourly_series:
            match = hourly_series[-1]
        if match:
            has_calibrated_daily = h_off in (24, 48, 72)
            h_day = h_off // 24 if has_calibrated_daily else None
            horizons.append(
                {
                    "horizon_label": f"+{h_off}h",
                    "offset_hours": h_off,
                    "timestamp": match["timestamp"],
                    "forecast_inputs": {
                        "temperature_c": match["temperature_c"],
                        "humidity_pct": match["humidity_pct"],
                        "precip_1h_mm": match["precip_1h_mm"],
                        "precip_24h_mm": match["precip_24h_mm"],
                        "wind_speed_kmh": match["wind_speed_kmh"],
                        "pressure_hpa": match["pressure_hpa"],
                    },
                    "projected_risk": {
                        "risk_level": match["projected_risk_level"],
                        "risk_score": match["projected_risk_score"],
                        "probabilities": match["projected_probabilities"],
                        "basis": "Snapshot classifier (risk-gb-v1) applied to Open-Meteo hourly forecast",
                    },
                    "calibrated_hazards": (
                        {
                            "horizon_days": h_day,
                            "window_label": f"Day +{h_day} ({h_off}h)",
                            "probabilities": cal_by_day[h_day],
                            "basis": f"Calibrated +{h_off}h forecaster (hazard-cal-v1) trained on 2015–2024 daily outcomes",
                        }
                        if h_day is not None
                        else None
                    ),
                }
            )

    # Escalation alerts & human-readable forecast narrative
    escalation_alerts: list[dict[str, Any]] = []
    if first_escalation:
        escalation_alerts.append(
            {
                "severity": "warning" if first_escalation["projected_risk_level"] == "high" else "watch",
                "title": f"Risk Escalation Expected at +{first_escalation['offset_hours']}h",
                "expected_time": first_escalation["timestamp"],
                "from_level": cur_pred["risk_level"],
                "to_level": first_escalation["projected_risk_level"],
                "explanation": explain_current_risk(
                    first_escalation["projected_risk_level"],
                    first_escalation["temperature_c"],
                    first_escalation["humidity_pct"],
                    first_escalation["precip_24h_mm"],
                    first_escalation["wind_speed_kmh"],
                    verified_clim_mean,
                ),
            }
        )

    # Hazard-specific threshold alerts (either calibrated prob >= 0.35 or forecast crossing physical threshold)
    peak_temp = max((p["temperature_c"] for p in hourly_series), default=current_temp)
    min_temp = min((p["temperature_c"] for p in hourly_series), default=current_temp)
    max_precip24 = max((p["precip_24h_mm"] for p in hourly_series), default=0.0)
    max_wind = max((p["wind_speed_kmh"] for p in hourly_series), default=current_wind)

    if max_precip24 >= 25.0 or max(cal_by_day[d]["heavy_rainfall"] for d in (1, 2, 3)) >= 0.35:
        pk = max(hourly_series, key=lambda p: p["precip_24h_mm"], default=None)
        escalation_alerts.append(
            {
                "severity": "warning" if max_precip24 >= 50.0 else "watch",
                "title": "Heavy Rainfall Hazard Signal",
                "expected_time": pk["timestamp"] if pk else None,
                "explanation": f"24h accumulated forecast precipitation peaks at {max_precip24:.1f} mm; calibrated 24–72h rainfall probability up to {round(max(cal_by_day[d]['heavy_rainfall'] for d in (1,2,3))*100)}%.",
            }
        )
    if peak_temp >= 40.0 or max(cal_by_day[d]["extreme_heat"] for d in (1, 2, 3)) >= 0.35:
        pk = max(hourly_series, key=lambda p: p["temperature_c"], default=None)
        anom_str = f" ({peak_temp - verified_clim_mean:+.1f} °C vs local DOY mean)" if verified_clim_mean is not None else ""
        escalation_alerts.append(
            {
                "severity": "warning" if peak_temp >= 42.0 else "watch",
                "title": "Extreme Heat Hazard Signal",
                "expected_time": pk["timestamp"] if pk else None,
                "explanation": f"Forecast temperature peaks at {peak_temp:.1f} °C{anom_str}; calibrated 24–72h extreme-heat probability up to {round(max(cal_by_day[d]['extreme_heat'] for d in (1,2,3))*100)}%.",
            }
        )
    if min_temp <= 8.0 or max(cal_by_day[d]["extreme_cold"] for d in (1, 2, 3)) >= 0.35:
        pk = min(hourly_series, key=lambda p: p["temperature_c"], default=None)
        anom_str = f" ({min_temp - verified_clim_mean:+.1f} °C vs local DOY mean)" if verified_clim_mean is not None else ""
        escalation_alerts.append(
            {
                "severity": "warning" if min_temp <= 4.0 else "watch",
                "title": "Cold Wave / Low Temperature Signal",
                "expected_time": pk["timestamp"] if pk else None,
                "explanation": f"Forecast temperature drops to {min_temp:.1f} °C{anom_str}; calibrated 24–72h extreme-cold probability up to {round(max(cal_by_day[d]['extreme_cold'] for d in (1,2,3))*100)}%.",
            }
        )
    if max_wind >= 30.0 or max(cal_by_day[d]["strong_winds"] for d in (1, 2, 3)) >= 0.35:
        pk = max(hourly_series, key=lambda p: p["wind_speed_kmh"], default=None)
        escalation_alerts.append(
            {
                "severity": "watch",
                "title": "Strong Wind Hazard Signal",
                "expected_time": pk["timestamp"] if pk else None,
                "explanation": f"Forecast 10m wind speeds reach {max_wind:.1f} km/h; calibrated 24–72h strong-wind probability up to {round(max(cal_by_day[d]['strong_winds'] for d in (1,2,3))*100)}%.",
            }
        )

    baseline_note = (
        f"verified local DOY baseline: {verified_clim_mean:.1f} °C"
        if verified_clim_mean is not None
        else "no local 2015–2024 DOY baseline available for this district"
    )
    narrative = (
        f"Over the next 72 hours at {name}, forecast temperatures range from {min_temp:.1f} °C to {peak_temp:.1f} °C "
        f"({baseline_note}), peak 24h rainfall reaches {max_precip24:.1f} mm, "
        f"and peak winds reach {max_wind:.1f} km/h."
    )

    return {
        "location": {
            "name": name,
            "city": city,
            "state": state,
            "latitude": round(float(lat), 4),
            "longitude": round(float(lon), 4),
            "source_type": source_type,
        },
        "climatology": clim,
        "current_classification": current_classification,
        "horizons": horizons,
        "calibrated_outlook": {
            "24h": cal_by_day[1],
            "48h": cal_by_day[2],
            "72h": cal_by_day[3],
        },
        "hazard_definitions": {
            "heavy_rainfall": {"label": "Heavy Rainfall", "threshold": "Daily precipitation >= 25.0 mm", "windows": "Day +1 (24h), Day +2 (48h), Day +3 (72h)"},
            "extreme_heat": {"label": "Extreme Heat", "threshold": "Daily max >= 40.0 °C or mean >= 35.0 °C", "windows": "Day +1 (24h), Day +2 (48h), Day +3 (72h)"},
            "extreme_cold": {"label": "Extreme Cold", "threshold": "Daily min <= 8.0 °C or mean <= 12.0 °C", "windows": "Day +1 (24h), Day +2 (48h), Day +3 (72h)"},
            "strong_winds": {"label": "Strong Winds", "threshold": "Daily mean 10m wind >= 22.0 km/h", "windows": "Day +1 (24h), Day +2 (48h), Day +3 (72h)"},
        },
        "hourly_series": hourly_series,
        "escalation_alerts": escalation_alerts,
        "peak_projected_point": peak_risk_point,
        "narrative": narrative,
        "forecast_provider": "Open-Meteo Hourly Forecast API",
        "forecaster_version": hazard_fc.version,
    }
