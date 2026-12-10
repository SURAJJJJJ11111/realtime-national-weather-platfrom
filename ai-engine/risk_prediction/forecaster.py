"""
Calibrated Multi-Horizon Weather Hazard Forecaster.

Separately trained on 2015-2020 historical daily records, calibrated on 2021-2022,
and evaluated on 2023-2024 held-out outcomes for 4 hazards:
  - heavy_rainfall
  - extreme_heat
  - extreme_cold
  - strong_winds
across 24h (1d), 48h (2d), and 72h (3d) horizons.
"""
from __future__ import annotations

import math
import os
from datetime import datetime, timezone
from typing import Optional

import joblib
import numpy as np

FORECAST_FEATURES = [
    "temp_mean_c",
    "humidity_pct",
    "precipitation_mm",
    "wind_speed_kmh",
    "doy_sin",
    "doy_cos",
    "temp_anomaly_c",
    "heat_humidity_index",
]

HAZARD_TYPES = ["heavy_rainfall", "extreme_heat", "extreme_cold", "strong_winds"]
HORIZON_DAYS = [1, 2, 3]


def build_forecast_features(
    temp_mean_c: float,
    humidity_pct: float = 60.0,
    precipitation_mm: float = 0.0,
    wind_speed_kmh: float = 10.0,
    surface_pressure_hpa: float = 1013.0,
    doy: int = 180,
    climatology_mean_c: Optional[float] = None,
) -> np.ndarray:
    t = float(temp_mean_c)
    h = max(0.0, min(100.0, float(humidity_pct)))
    p = max(0.0, float(precipitation_mm))
    w = max(0.0, float(wind_speed_kmh))
    _ = surface_pressure_hpa  # intentionally excluded to avoid MSLP vs station-pressure elevation bias
    angle = 2.0 * math.pi * (max(1, min(366, int(doy))) / 365.25)
    temp_anom = (t - float(climatology_mean_c)) if climatology_mean_c is not None else 0.0
    return np.array(
        [[
            t,
            h,
            p,
            w,
            math.sin(angle),
            math.cos(angle),
            temp_anom,
            t + 0.1 * h,
        ]],
        dtype=float,
    )


class HazardForecaster:
    """Loads calibrated future hazard models from hazard_forecaster_v1.joblib."""

    _DEFAULT_MODEL = os.path.join(
        os.path.dirname(__file__), "..", "trained_models", "hazard_forecaster_v1.joblib"
    )

    def __init__(self, model_path: Optional[str] = None):
        path = os.path.abspath(model_path or self._DEFAULT_MODEL)
        if not os.path.exists(path):
            raise FileNotFoundError(
                f"Trained hazard forecaster not found at {path}. Run ai-engine/risk_prediction/train_forecaster.py first."
            )
        bundle = joblib.load(path)
        self.models: dict[str, dict[int, object]] = bundle["models"]
        self.version: str = str(bundle.get("version", "hazard-cal-v1"))
        self.thresholds: dict[str, str] = bundle.get("thresholds", {})

    def predict_hazards(
        self,
        horizon_days: int,
        temp_mean_c: float,
        humidity_pct: float = 60.0,
        precipitation_mm: float = 0.0,
        wind_speed_kmh: float = 10.0,
        surface_pressure_hpa: float = 1013.0,
        doy: Optional[int] = None,
        climatology_mean_c: Optional[float] = None,
    ) -> dict[str, float]:
        if doy is None:
            doy = datetime.now(timezone.utc).timetuple().tm_yday
        h_day = min(3, max(1, int(horizon_days)))
        X = build_forecast_features(
            temp_mean_c=temp_mean_c,
            humidity_pct=humidity_pct,
            precipitation_mm=precipitation_mm,
            wind_speed_kmh=wind_speed_kmh,
            surface_pressure_hpa=surface_pressure_hpa,
            doy=doy,
            climatology_mean_c=climatology_mean_c,
        )
        probs: dict[str, float] = {}
        for hazard in HAZARD_TYPES:
            clf = self.models.get(hazard, {}).get(h_day)
            if clf is None:
                probs[hazard] = 0.0
                continue
            proba = clf.predict_proba(X)[0]
            # class 1 is positive hazard event
            classes = list(getattr(clf, "classes_", [0, 1]))
            pos_idx = classes.index(1) if 1 in classes else -1
            p_val = float(proba[pos_idx]) if pos_idx >= 0 else 0.0
            probs[hazard] = round(max(0.0, min(1.0, p_val)), 4)
        return probs
