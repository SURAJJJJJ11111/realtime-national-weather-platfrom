"""
Train calibrated future weather hazard forecasting models with strict
chronological anti-leakage splits:
  - Train:       2015-01-01 to 2020-12-31
  - Calibration: 2021-01-01 to 2022-12-31 (CalibratedClassifierCV sigmoid)
  - Test:        2023-01-01 to 2024-12-31

Predicts real future hazard outcomes at +1d (24h), +2d (48h), +3d (72h)
from current-day weather + seasonal/climatology features only.
"""
from __future__ import annotations

import json
import math
import os
import sys
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import average_precision_score, brier_score_loss, f1_score, roc_auc_score

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(_HERE, "..")))

from risk_prediction.forecaster import FORECAST_FEATURES, HAZARD_TYPES, HORIZON_DAYS

_ROOT = os.path.abspath(os.path.join(_HERE, "..", ".."))
_OM_CSV = os.environ.get(
    "OM_CSV",
    os.path.join(_ROOT, "experiments", "data", "open_meteo_dataset.csv"),
)
_MODEL_OUT = os.path.join(_HERE, "..", "trained_models", "hazard_forecaster_v1.joblib")
_EVAL_OUT = os.path.join(_ROOT, "results", "hazard_forecaster_eval.json")
_EVAL_MOUNT_OUT = os.path.join(_HERE, "..", "trained_models", "hazard_forecaster_eval.json")


def _compute_hazard_labels(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["heavy_rainfall"] = (df["precipitation_mm"] >= 25.0).astype(int)
    df["extreme_heat"] = ((df["temp_max_c"] >= 40.0) | (df["temp_mean_c"] >= 35.0)).astype(int)
    df["extreme_cold"] = ((df["temp_min_c"] <= 8.0) | (df["temp_mean_c"] <= 12.0)).astype(int)
    df["strong_winds"] = (df["wind_speed_kmh"] >= 22.0).astype(int)
    return df


def main() -> None:
    if not os.path.exists(_OM_CSV):
        raise FileNotFoundError(f"Dataset not found: {_OM_CSV}")

    df = pd.read_csv(_OM_CSV)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values(["city", "date"]).reset_index(drop=True)
    df["doy"] = df["date"].dt.dayofyear

    # Compute city-DOY climatology strictly from 2015-2020 training period (zero leakage)
    train_mask = df["date"] <= "2020-12-31"
    clim = (
        df[train_mask]
        .groupby(["city", "doy"])["temp_mean_c"]
        .mean()
        .rename("clim_mean_c")
        .reset_index()
    )
    df = df.merge(clim, on=["city", "doy"], how="left")
    df["clim_mean_c"] = df["clim_mean_c"].fillna(25.5)

    angle = 2.0 * np.pi * (df["doy"] / 365.25)
    df["doy_sin"] = np.sin(angle)
    df["doy_cos"] = np.cos(angle)
    df["temp_anomaly_c"] = df["temp_mean_c"] - df["clim_mean_c"]
    df["heat_humidity_index"] = df["temp_mean_c"] + 0.1 * df["humidity_pct"]

    df = _compute_hazard_labels(df)

    # Create shifted future targets per city so cities never bleed into each other
    for h in HORIZON_DAYS:
        for hazard in HAZARD_TYPES:
            df[f"target_{hazard}_d{h}"] = df.groupby("city")[hazard].shift(-h)

    models: dict[str, dict[int, object]] = {hz: {} for hz in HAZARD_TYPES}
    metrics: dict[str, dict[str, dict]] = {hz: {} for hz in HAZARD_TYPES}

    for hazard in HAZARD_TYPES:
        for h in HORIZON_DAYS:
            target_col = f"target_{hazard}_d{h}"
            sub = df.dropna(subset=[target_col]).copy()
            sub[target_col] = sub[target_col].astype(int)

            tr = sub[sub["date"] <= "2020-12-31"]
            cal = sub[(sub["date"] >= "2021-01-01") & (sub["date"] <= "2022-12-31")]
            te = sub[sub["date"] >= "2023-01-01"]

            X_tr, y_tr = tr[FORECAST_FEATURES].to_numpy(), tr[target_col].to_numpy()
            X_cal, y_cal = cal[FORECAST_FEATURES].to_numpy(), cal[target_col].to_numpy()
            X_te, y_te = te[FORECAST_FEATURES].to_numpy(), te[target_col].to_numpy()

            base = GradientBoostingClassifier(
                n_estimators=80,
                max_depth=3,
                learning_rate=0.08,
                random_state=42,
            )
            base.fit(X_tr, y_tr)

            calibrated = CalibratedClassifierCV(estimator=base, cv="prefit", method="sigmoid")
            calibrated.fit(X_cal, y_cal)

            prob_te = calibrated.predict_proba(X_te)[:, 1]
            pred_te = (prob_te >= 0.5).astype(int)

            brier = float(brier_score_loss(y_te, prob_te))
            auc = float(roc_auc_score(y_te, prob_te)) if len(np.unique(y_te)) > 1 else None
            pr_auc = float(average_precision_score(y_te, prob_te)) if len(np.unique(y_te)) > 1 else None
            f1 = float(f1_score(y_te, pred_te, zero_division=0))

            # 10-bin Expected Calibration Error (ECE)
            bins = np.linspace(0.0, 1.0, 11)
            ece = 0.0
            for b_i in range(10):
                mask = (prob_te >= bins[b_i]) & (prob_te < bins[b_i + 1] if b_i < 9 else prob_te <= bins[b_i + 1])
                if mask.any():
                    ece += (mask.sum() / len(y_te)) * abs(float(y_te[mask].mean()) - float(prob_te[mask].mean()))

            models[hazard][h] = calibrated
            metrics[hazard][f"{h * 24}h"] = {
                "train_samples": int(len(tr)),
                "calibration_samples": int(len(cal)),
                "test_samples": int(len(te)),
                "test_positive_rate": round(float(y_te.mean()), 4),
                "brier_score": round(brier, 4),
                "ece_10bin": round(float(ece), 4),
                "roc_auc": round(auc, 4) if auc is not None else None,
                "pr_auc": round(pr_auc, 4) if pr_auc is not None else None,
                "f1_at_0_5": round(f1, 4),
            }
            print(
                f"[{hazard} +{h*24}h] pos={y_te.mean():.3f} | Brier={brier:.4f} | ECE={ece:.4f} | AUC={auc:.4f} | PR-AUC={pr_auc:.4f} | F1={f1:.4f}"
            )

    bundle = {
        "models": models,
        "features": FORECAST_FEATURES,
        "version": "hazard-cal-v1",
        "thresholds": {
            "heavy_rainfall": "daily_precipitation >= 25.0 mm",
            "extreme_heat": "temp_max >= 40.0 C or temp_mean >= 35.0 C",
            "extreme_cold": "temp_min <= 8.0 C or temp_mean <= 12.0 C",
            "strong_winds": "wind_speed_mean >= 22.0 km/h",
        },
    }
    os.makedirs(os.path.dirname(_MODEL_OUT), exist_ok=True)
    joblib.dump(bundle, _MODEL_OUT)

    eval_payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "version": "hazard-cal-v1",
        "algorithm": "GradientBoostingClassifier(n_estimators=80, max_depth=3) + CalibratedClassifierCV(sigmoid, prefit)",
        "split_protocol": {
            "train": "2015-01-01 to 2020-12-31",
            "calibration": "2021-01-01 to 2022-12-31",
            "test": "2023-01-01 to 2024-12-31",
            "leakage_guard": "strictly lagged features at day t predicting day t+h; climatology computed on 2015-2020 only",
        },
        "thresholds": bundle["thresholds"],
        "metrics": metrics,
    }
    for out_path in (_EVAL_OUT, _EVAL_MOUNT_OUT):
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump(eval_payload, fh, indent=2)
    print(f"Saved calibrated forecaster to {_MODEL_OUT}")


if __name__ == "__main__":
    main()
