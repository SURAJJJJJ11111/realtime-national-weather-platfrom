"""
AI REST endpoints — Phase 4.

Exposes:
  POST /ai/classify        – classify a report description into 7 event categories
  POST /ai/verify          – compute credibility score for a report
  POST /ai/detect-duplicates – check if two texts describe the same event
"""
import sys
import os
import json
import logging
from typing import Optional
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.rate_limit import limiter
from app.database.session import get_db

logger = logging.getLogger(__name__)
router = APIRouter()

# ── Path helpers so ai-engine modules are importable ─────────────────────────
# In Docker, /app is backend/. The ai-engine lives at /ai-engine/.
# Locally it lives at ../../ai-engine relative to this file.
_HERE = os.path.dirname(__file__)
_AI_ENGINE_PATH = os.path.abspath(os.path.join(_HERE, "..", "..", "..", "..", "..", "ai-engine"))
if _AI_ENGINE_PATH not in sys.path:
    sys.path.insert(0, _AI_ENGINE_PATH)

# ── Schemas ───────────────────────────────────────────────────────────────────

class ClassifyRequest(BaseModel):
    description: str = Field(..., min_length=3, max_length=5000, description="Report text to classify")

class ClassifyResponse(BaseModel):
    category: str
    confidence: float
    model_version: str
    processed_at: str

class VerifyRequest(BaseModel):
    description: str = Field(..., min_length=3, max_length=5000)
    reporter_reliability: float = Field(default=0.5, ge=0.0, le=1.0)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    state: Optional[str] = None
    reported_temperature: Optional[float] = None
    api_temperature: Optional[float] = None
    api_humidity: Optional[float] = None
    city: Optional[str] = None
    use_nasa_power: bool = True

class VerifyResponse(BaseModel):
    credibility_score: float
    text_score: float
    source_reliability_score: float
    location_consistency_score: float
    physical_plausibility_score: float
    outcome: str
    explanation: str
    is_physically_implausible: bool
    is_location_mismatch: bool
    api_reference_temp: Optional[float]
    api_reference_humidity: Optional[float]
    processed_at: str
    nasa_reference_temp: Optional[float] = None

class DuplicateRequest(BaseModel):
    text_a: str = Field(..., min_length=3, max_length=5000)
    text_b: str = Field(..., min_length=3, max_length=5000)
    lat_a: Optional[float] = None
    lon_a: Optional[float] = None
    lat_b: Optional[float] = None
    lon_b: Optional[float] = None
    time_a: Optional[datetime] = None
    time_b: Optional[datetime] = None
    category_a: Optional[str] = None
    category_b: Optional[str] = None
    similarity_threshold: float = Field(default=0.85, ge=0.0, le=1.0)

class DuplicateResponse(BaseModel):
    is_candidate_duplicate: bool
    similarity_score: float
    geographic_distance_km: Optional[float]
    time_delta_hours: Optional[float]
    merge_recommended: bool
    evidence_summary: str
    processed_at: str


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post(
    "/classify",
    response_model=ClassifyResponse,
    summary="Classify a weather report into one of 7 event categories",
)
@limiter.limit("30/minute")
def classify_report(request: Request, payload: ClassifyRequest):
    """
    Run the trained TF-IDF + LogisticRegression classifier on the given
    description and return the predicted category and confidence score.
    """
    try:
        from classification.classifier import WeatherClassifier
        clf = WeatherClassifier()
        result = clf.predict(payload.description)
        return ClassifyResponse(
            category=result["category"],
            confidence=round(result["confidence"], 4),
            model_version=result["model_version"],
            processed_at=result["processed_at"],
        )
    except FileNotFoundError as e:
        logger.error("Classifier model not found: %s", e)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Classification model not loaded. Run ai-engine/classification/train.py first.",
        )
    except Exception as e:
        logger.error("Classification error: %s", e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Classification failed: {str(e)}",
        )


@router.post(
    "/verify",
    response_model=VerifyResponse,
    summary="Compute a credibility score for an incoming weather report",
)
@limiter.limit("30/minute")
def verify_report(request: Request, payload: VerifyRequest):
    """
    Run the credibility verification engine on the submitted report fields.
    Returns four sub-scores, a combined credibility score, and a human-readable
    explanation suitable for the admin moderation panel.
    """
    try:
        from verification.verifier import compute_credibility
        from verification.climatology import get_city_doy_climatology, get_nasa_city_doy_climatology

        om_clim = get_city_doy_climatology(payload.city) if payload.city else None
        nasa_clim = (
            get_nasa_city_doy_climatology(payload.city)
            if (payload.city and payload.use_nasa_power)
            else None
        )
        result = compute_credibility(
            description=payload.description,
            reporter_reliability=payload.reporter_reliability,
            declared_lat=payload.latitude,
            declared_lon=payload.longitude,
            state=payload.state,
            reported_temp=payload.reported_temperature,
            api_temp=payload.api_temperature,
            api_humidity=payload.api_humidity,
            climatology_mean=om_clim.get("mean") if om_clim else None,
            climatology_std=om_clim.get("std") if om_clim else None,
            daily_temp_min=om_clim.get("min") if om_clim else None,
            daily_temp_max=om_clim.get("max") if om_clim else None,
            nasa_climatology_mean=nasa_clim.get("mean") if nasa_clim else None,
            nasa_climatology_std=nasa_clim.get("std") if nasa_clim else None,
            nasa_daily_temp_min=nasa_clim.get("min") if nasa_clim else None,
            nasa_daily_temp_max=nasa_clim.get("max") if nasa_clim else None,
        )
        return VerifyResponse(
            credibility_score=result.credibility_score,
            text_score=result.text_score,
            source_reliability_score=result.source_reliability_score,
            location_consistency_score=result.location_consistency_score,
            physical_plausibility_score=result.physical_plausibility_score,
            outcome=result.outcome,
            explanation=result.explanation,
            is_physically_implausible=result.is_physically_implausible,
            is_location_mismatch=result.is_location_mismatch,
            api_reference_temp=result.api_reference_temp,
            api_reference_humidity=result.api_reference_humidity,
            processed_at=result.processed_at,
            nasa_reference_temp=result.nasa_reference_temp,
        )
    except Exception as e:
        logger.error("Verification error: %s", e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Verification failed: {str(e)}",
        )


class RiskRequest(BaseModel):
    temperature_c: float
    humidity_pct: float = Field(default=60.0, ge=0.0, le=100.0)
    precipitation_mm: float = Field(default=0.0, ge=0.0)
    wind_speed_kmh: float = Field(default=10.0, ge=0.0)
    surface_pressure_hpa: float = Field(default=1013.0, ge=500.0, le=1100.0)
    climatology_mean_c: Optional[float] = None


class RiskResponse(BaseModel):
    risk_level: str
    confidence: float
    probabilities: dict[str, float]
    model_version: str
    processed_at: str


@router.post(
    "/predict-risk",
    response_model=RiskResponse,
    summary="Predict weather hazard risk level (low, moderate, high) using ML",
)
@limiter.limit("30/minute")
def predict_risk(request: Request, payload: RiskRequest):
    try:
        from risk_prediction.predictor import WeatherRiskPredictor
        predictor = WeatherRiskPredictor()
        result = predictor.predict(
            temperature_c=payload.temperature_c,
            humidity_pct=payload.humidity_pct,
            precipitation_mm=payload.precipitation_mm,
            wind_speed_kmh=payload.wind_speed_kmh,
            surface_pressure_hpa=payload.surface_pressure_hpa,
            climatology_mean_c=payload.climatology_mean_c,
        )
        return RiskResponse(**result)
    except FileNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))
    except Exception as e:
        logger.error("Risk prediction error: %s", e)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Risk prediction failed: {e}")


_FEATURE_LABELS = {
    "temperature_c": "Temperature (°C)",
    "humidity_pct": "Relative Humidity (%)",
    "precipitation_mm": "Precipitation (mm)",
    "wind_speed_kmh": "Wind Speed (km/h)",
    "surface_pressure_hpa": "Surface Pressure (hPa)",
    "temp_deviation_c": "Climatology Deviation (|ΔT|)",
    "heat_humidity_index": "Heat-Humidity Index",
    "precip_wind_interaction": "Precip × Wind Interaction",
}


def _load_eval_json(filename: str) -> Optional[dict]:
    candidates = [
        os.path.join(_AI_ENGINE_PATH, "trained_models", filename),
        os.path.abspath(os.path.join(_HERE, "..", "..", "..", "..", "results", filename)),
        os.path.abspath(os.path.join(_HERE, "..", "..", "..", "..", "..", "results", filename)),
        os.path.join("/results", filename),
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    return json.load(fh)
            except Exception:
                return None
    return None


@router.get(
    "/live-risk-overview",
    summary="Run ML risk prediction across all live OpenWeatherMap API districts and IoT stations",
)
def live_risk_overview(db: Session = Depends(get_db)):
    try:
        from risk_prediction.predictor import RISK_FEATURES, WeatherRiskPredictor
        from app.services.forecast_service import explain_current_risk, get_location_climatology
        predictor = WeatherRiskPredictor()
    except FileNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))

    predictions = []
    api_count = 0
    hardware_count = 0
    simulated_count = 0
    clim_cache: dict[str, dict] = {}

    def _clim(city_name: Optional[str]) -> dict:
        key = (city_name or "").strip().lower()
        if key not in clim_cache:
            clim_cache[key] = get_location_climatology(city_name)
        return clim_cache[key]

    # 1. Latest live OpenWeatherMap API readings per (city, state)
    api_rows = db.execute(
        text(
            """
            SELECT DISTINCT ON (COALESCE(city, ''), COALESCE(state, ''))
                id::text, city, state, latitude, longitude, temperature, humidity, pressure,
                wind_speed, rain_1h, weather_condition, recorded_at
            FROM weather_api_readings
            WHERE temperature IS NOT NULL
            ORDER BY COALESCE(city, ''), COALESCE(state, ''), recorded_at DESC
            """
        )
    ).mappings().all()

    for row in api_rows:
        temp = float(row["temperature"])
        hum = float(row["humidity"] if row["humidity"] is not None else 60.0)
        pres = float(row["pressure"] if row["pressure"] is not None else 1013.0)
        wind = float(row["wind_speed"] if row["wind_speed"] is not None else 10.0)
        rain = float(row["rain_1h"] if row["rain_1h"] is not None else 0.0)
        clim = _clim(row["city"])
        clim_mean: Optional[float] = clim["mean_c"] if clim.get("is_verified_local") else None
        pred = predictor.predict(
            temperature_c=temp,
            humidity_pct=hum,
            precipitation_mm=rain,
            wind_speed_kmh=wind,
            surface_pressure_hpa=pres,
            climatology_mean_c=None,
        )
        api_count += 1
        predictions.append(
            {
                "id": f"api-{row['id']}",
                "name": row["city"] or "Unknown District",
                "city": row["city"],
                "state": row["state"],
                "latitude": float(row["latitude"]) if row["latitude"] is not None else None,
                "longitude": float(row["longitude"]) if row["longitude"] is not None else None,
                "source_type": "OpenWeatherMap API",
                "is_simulated": False,
                "temperature_c": round(temp, 2),
                "humidity_pct": round(hum, 1),
                "pressure_hpa": round(pres, 1),
                "wind_speed_kmh": round(wind, 1),
                "precipitation_mm": round(rain, 2),
                "climatology_mean_c": clim_mean,
                "is_verified_baseline": bool(clim.get("is_verified_local")),
                "baseline_source": clim["baseline_source"],
                "weather_condition": row["weather_condition"],
                "risk_level": pred["risk_level"],
                "confidence": pred["confidence"],
                "probabilities": pred["probabilities"],
                "reason": explain_current_risk(pred["risk_level"], temp, hum, rain, wind, clim_mean),
                "recorded_at": row["recorded_at"].isoformat() if row["recorded_at"] else None,
            }
        )

    # 2. Latest readings from physical hardware & simulated IoT stations
    station_rows = db.execute(
        text(
            """
            SELECT DISTINCT ON (s.id)
                s.id, s.name, s.city, s.state, s.latitude, s.longitude, s.is_simulated,
                sr.temperature, sr.humidity, sr.pressure, sr.wind_speed, sr.rain_mm, sr.recorded_at
            FROM stations s
            JOIN sensor_readings sr ON sr.station_id = s.id
            WHERE sr.temperature IS NOT NULL
            ORDER BY s.id, sr.recorded_at DESC
            """
        )
    ).mappings().all()

    for row in station_rows:
        temp = float(row["temperature"])
        hum = float(row["humidity"] if row["humidity"] is not None else 60.0)
        pres = float(row["pressure"] if row["pressure"] is not None else 1013.0)
        wind = float(row["wind_speed"] if row["wind_speed"] is not None else 10.0)
        rain = float(row["rain_mm"] if row["rain_mm"] is not None else 0.0)
        city_name = row["city"] or row["name"]
        clim = _clim(city_name)
        clim_mean: Optional[float] = clim["mean_c"] if clim.get("is_verified_local") else None
        pred = predictor.predict(
            temperature_c=temp,
            humidity_pct=hum,
            precipitation_mm=rain,
            wind_speed_kmh=wind,
            surface_pressure_hpa=pres,
            climatology_mean_c=None,
        )
        is_sim = bool(row["is_simulated"])
        if is_sim:
            simulated_count += 1
        else:
            hardware_count += 1
        predictions.append(
            {
                "id": f"st-{row['id']}",
                "name": row["name"],
                "city": city_name,
                "state": row["state"],
                "latitude": float(row["latitude"]) if row["latitude"] is not None else None,
                "longitude": float(row["longitude"]) if row["longitude"] is not None else None,
                "source_type": "Simulated IoT" if is_sim else "Arduino Hardware",
                "is_simulated": is_sim,
                "temperature_c": round(temp, 2),
                "humidity_pct": round(hum, 1),
                "pressure_hpa": round(pres, 1),
                "wind_speed_kmh": round(wind, 1),
                "precipitation_mm": round(rain, 2),
                "climatology_mean_c": clim_mean,
                "is_verified_baseline": bool(clim.get("is_verified_local")),
                "baseline_source": clim["baseline_source"],
                "weather_condition": "Hardware Telemetry" if not is_sim else "Simulated Node",
                "risk_level": pred["risk_level"],
                "confidence": pred["confidence"],
                "probabilities": pred["probabilities"],
                "reason": explain_current_risk(pred["risk_level"], temp, hum, rain, wind, clim_mean),
                "recorded_at": row["recorded_at"].isoformat() if row["recorded_at"] else None,
            }
        )

    # Sort highest risk first (high prob + moderate prob), with hardware stations easy to spot
    risk_rank = {"high": 2, "moderate": 1, "low": 0}
    predictions.sort(
        key=lambda p: (
            risk_rank.get(p["risk_level"], 0),
            p["probabilities"].get("high", 0.0) + 0.5 * p["probabilities"].get("moderate", 0.0),
        ),
        reverse=True,
    )

    high_count = sum(1 for p in predictions if p["risk_level"] == "high")
    moderate_count = sum(1 for p in predictions if p["risk_level"] == "moderate")
    low_count = sum(1 for p in predictions if p["risk_level"] == "low")

    importances = []
    if hasattr(predictor.model, "feature_importances_"):
        for feat, imp in zip(RISK_FEATURES, predictor.model.feature_importances_):
            importances.append(
                {
                    "feature": feat,
                    "label": _FEATURE_LABELS.get(feat, feat),
                    "importance": round(float(imp), 4),
                }
            )
        importances.sort(key=lambda x: x["importance"], reverse=True)

    risk_eval = _load_eval_json("risk_predictor_eval.json")
    hazard_eval = _load_eval_json("hazard_forecaster_eval.json")
    classifier_eval = _load_eval_json("classifier_eval.json")
    ablation_eval = _load_eval_json("nasa_ablation_eval.json")

    return {
        "model_version": predictor.version,
        "summary": {
            "total_evaluated": len(predictions),
            "api_count": api_count,
            "hardware_count": hardware_count,
            "simulated_count": simulated_count,
            "high_count": high_count,
            "moderate_count": moderate_count,
            "low_count": low_count,
        },
        "live_predictions": predictions,
        "feature_importances": importances,
        "eval_metrics": {
            "risk_predictor": risk_eval,
            "hazard_forecaster": hazard_eval,
            "classifier_summary": {
                "best_model": "char_ngram_linear_svc",
                "accuracy": classifier_eval.get("models", {}).get("char_ngram_linear_svc", {}).get("accuracy_mean"),
                "macro_f1": classifier_eval.get("models", {}).get("char_ngram_linear_svc", {}).get("macro_f1_mean"),
            }
            if classifier_eval
            else None,
            "verifier_ablation": ablation_eval.get("combined") if ablation_eval else None,
        },
    }


@router.get(
    "/forecast-risk",
    summary="72-hour Open-Meteo hourly forecast + projected risk + calibrated hazard probabilities",
)
def forecast_risk(
    lat: float,
    lon: float,
    city: Optional[str] = None,
    state: Optional[str] = None,
    name: str = "Selected Location",
    source_type: str = "OpenWeatherMap API",
    temp: float = 28.0,
    humidity: float = 60.0,
    precip: float = 0.0,
    wind: float = 10.0,
    pressure: float = 1013.0,
):
    try:
        from app.services.forecast_service import build_forecast_risk_analysis
        return build_forecast_risk_analysis(
            lat=lat,
            lon=lon,
            city=city,
            state=state,
            name=name,
            source_type=source_type,
            current_temp=temp,
            current_humidity=humidity,
            current_precip=precip,
            current_wind=wind,
            current_pressure=pressure,
        )
    except FileNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))
    except Exception as e:
        logger.error("Forecast risk error: %s", e)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Forecast unavailable: {e}")


@router.post(
    "/detect-duplicates",
    response_model=DuplicateResponse,
    summary="Check whether two reports likely describe the same weather event",
)
@limiter.limit("30/minute")
def detect_duplicates(request: Request, payload: DuplicateRequest):
    """
    Use Sentence Transformers (all-MiniLM-L6-v2) + geographic distance + time
    delta to determine whether two reports are plausible duplicates.

    Note: Sentence Transformers downloads ~90 MB on first call. Subsequent
    calls use the cached model (~1-2 seconds per pair).
    """
    try:
        from deduplication.deduplicator import check_duplicate
        result = check_duplicate(
            text_a=payload.text_a,
            text_b=payload.text_b,
            lat_a=payload.lat_a,
            lon_a=payload.lon_a,
            lat_b=payload.lat_b,
            lon_b=payload.lon_b,
            time_a=payload.time_a,
            time_b=payload.time_b,
            category_a=payload.category_a,
            category_b=payload.category_b,
            similarity_threshold=payload.similarity_threshold,
        )
        return DuplicateResponse(
            is_candidate_duplicate=result.is_candidate_duplicate,
            similarity_score=result.similarity_score,
            geographic_distance_km=result.geographic_distance_km,
            time_delta_hours=result.time_delta_hours,
            merge_recommended=result.merge_recommended,
            evidence_summary=result.evidence_summary,
            processed_at=result.processed_at,
        )
    except Exception as e:
        logger.error("Duplicate detection error: %s", e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Duplicate detection failed: {str(e)}",
        )
