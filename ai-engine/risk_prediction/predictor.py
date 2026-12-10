"""
Weather Risk Prediction Engine — Phase 7 AI Module.

Predicts meteorological hazard risk level ("low", "moderate", "high") from
live or historical weather features using a trained GradientBoostingClassifier
(ai-engine/trained_models/risk_predictor_v1.joblib).
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Optional

import joblib
import numpy as np

RISK_FEATURES = [
    "temperature_c",
    "humidity_pct",
    "precipitation_mm",
    "wind_speed_kmh",
    "surface_pressure_hpa",
    "temp_deviation_c",
    "heat_humidity_index",
    "precip_wind_interaction",
]

RISK_LABELS = ["low", "moderate", "high"]


def build_feature_vector(
    temperature_c: float,
    humidity_pct: float = 60.0,
    precipitation_mm: float = 0.0,
    wind_speed_kmh: float = 10.0,
    surface_pressure_hpa: float = 1013.0,
    climatology_mean_c: Optional[float] = None,
) -> np.ndarray:
    t = float(temperature_c)
    h = float(humidity_pct)
    p = max(0.0, float(precipitation_mm))
    w = max(0.0, float(wind_speed_kmh))
    pres = float(surface_pressure_hpa)
    ref_t = float(climatology_mean_c) if climatology_mean_c is not None else 25.5
    return np.array(
        [[
            t,
            h,
            p,
            w,
            pres,
            abs(t - ref_t),
            t + 0.1 * h,
            p * w,
        ]],
        dtype=float,
    )


class WeatherRiskPredictor:
    """Loads the trained risk_predictor_v1.joblib model for real-time inference."""

    _DEFAULT_MODEL = os.path.join(
        os.path.dirname(__file__), "..", "trained_models", "risk_predictor_v1.joblib"
    )

    def __init__(self, model_path: Optional[str] = None):
        path = os.path.abspath(model_path or self._DEFAULT_MODEL)
        if not os.path.exists(path):
            raise FileNotFoundError(
                f"Trained risk model not found at {path}. Run ai-engine/risk_prediction/train.py first."
            )
        bundle = joblib.load(path)
        self.model = bundle["model"]
        self.classes = list(bundle.get("classes", RISK_LABELS))
        self.version = str(bundle.get("version", "risk-v1"))

    def predict(
        self,
        temperature_c: float,
        humidity_pct: float = 60.0,
        precipitation_mm: float = 0.0,
        wind_speed_kmh: float = 10.0,
        surface_pressure_hpa: float = 1013.0,
        climatology_mean_c: Optional[float] = None,
    ) -> dict:
        X = build_feature_vector(
            temperature_c=temperature_c,
            humidity_pct=humidity_pct,
            precipitation_mm=precipitation_mm,
            wind_speed_kmh=wind_speed_kmh,
            surface_pressure_hpa=surface_pressure_hpa,
            climatology_mean_c=climatology_mean_c,
        )
        proba = self.model.predict_proba(X)[0]
        best_idx = int(np.argmax(proba))
        risk_level = str(self.classes[best_idx])
        confidence = round(float(proba[best_idx]), 4)
        probabilities = {
            str(self.classes[i]): round(float(proba[i]), 4)
            for i in range(len(self.classes))
        }
        return {
            "risk_level": risk_level,
            "confidence": confidence,
            "probabilities": probabilities,
            "model_version": self.version,
            "processed_at": datetime.now(timezone.utc).isoformat(),
        }
