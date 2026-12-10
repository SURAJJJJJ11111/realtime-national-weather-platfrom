"""
Train and chronologically evaluate the Weather Risk Prediction model
(GradientBoostingClassifier) on 2015-2024 historical weather datasets
(NASA POWER + Open-Meteo).

Outputs:
  - ai-engine/trained_models/risk_predictor_v1.joblib
  - results/risk_predictor_eval.json
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import accuracy_score, classification_report, f1_score

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "ai-engine"))

from risk_prediction.predictor import RISK_FEATURES, RISK_LABELS  # noqa: E402

OM_CSV = os.path.join(ROOT, "experiments", "data", "open_meteo_dataset.csv")
NASA_CSV = os.path.join(ROOT, "experiments", "data", "nasa_power_dataset.csv")
MODEL_OUT = os.path.join(ROOT, "ai-engine", "trained_models", "risk_predictor_v1.joblib")
EVAL_OUT = os.path.join(ROOT, "results", "risk_predictor_eval.json")


def assign_risk_label(row: pd.Series) -> str:
    """Assign physical weather risk tier (low / moderate / high)."""
    p = float(row["precipitation_mm"])
    tmax = float(row["temp_max_c"])
    tmin = float(row["temp_min_c"])
    w = float(row["wind_speed_kmh"])

    if p >= 35.0 or tmax >= 42.0 or w >= 40.0 or tmin <= 2.0:
        return "high"
    if p >= 15.0 or tmax >= 38.0 or w >= 25.0 or tmin <= 6.0:
        return "moderate"
    return "low"


def prepare_features(df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame()
    out["temperature_c"] = df["temp_mean_c"].astype(float)
    out["humidity_pct"] = df["humidity_pct"].astype(float)
    out["precipitation_mm"] = df["precipitation_mm"].clip(lower=0.0).astype(float)
    out["wind_speed_kmh"] = df["wind_speed_kmh"].clip(lower=0.0).astype(float)
    out["surface_pressure_hpa"] = df["surface_pressure_hpa"].astype(float)
    out["temp_deviation_c"] = (out["temperature_c"] - 25.5).abs()
    out["heat_humidity_index"] = out["temperature_c"] + 0.1 * out["humidity_pct"]
    out["precip_wind_interaction"] = out["precipitation_mm"] * out["wind_speed_kmh"]
    return out[RISK_FEATURES]


def main() -> None:
    frames = []
    for path in (OM_CSV, NASA_CSV):
        if os.path.exists(path):
            frames.append(pd.read_csv(path))
    if not frames:
        raise FileNotFoundError("Historical datasets not found. Run experiments/fetch_nasa_power.py first.")

    df = pd.concat(frames, ignore_index=True).dropna(
        subset=["temp_mean_c", "temp_max_c", "temp_min_c", "humidity_pct", "precipitation_mm", "wind_speed_kmh", "surface_pressure_hpa"]
    )
    df["risk_label"] = df.apply(assign_risk_label, axis=1)

    train_df = df[df["date"] <= "2020-12-31"].reset_index(drop=True)
    test_df = df[df["date"] >= "2023-01-01"].reset_index(drop=True)

    X_train = prepare_features(train_df)
    y_train = train_df["risk_label"].to_numpy()
    X_test = prepare_features(test_df)
    y_test = test_df["risk_label"].to_numpy()

    clf = GradientBoostingClassifier(
        n_estimators=100,
        max_depth=3,
        learning_rate=0.1,
        random_state=42,
    )
    clf.fit(X_train, y_train)
    preds = clf.predict(X_test)

    acc = round(float(accuracy_score(y_test, preds)), 4)
    macro_f1 = round(float(f1_score(y_test, preds, average="macro")), 4)
    report = classification_report(y_test, preds, labels=RISK_LABELS, output_dict=True, zero_division=0)

    os.makedirs(os.path.dirname(MODEL_OUT), exist_ok=True)
    joblib.dump(
        {
            "model": clf,
            "classes": list(clf.classes_),
            "features": RISK_FEATURES,
            "version": "risk-gb-v1",
            "trained_at": datetime.now(timezone.utc).isoformat(),
        },
        MODEL_OUT,
    )
    print(f"Saved trained risk model -> {MODEL_OUT}")

    eval_payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "algorithm": "GradientBoostingClassifier(n_estimators=100, max_depth=3)",
        "train_period": "2015-01-01 to 2020-12-31",
        "test_period": "2023-01-01 to 2024-12-31",
        "train_samples": int(len(train_df)),
        "test_samples": int(len(test_df)),
        "accuracy": acc,
        "macro_f1": macro_f1,
        "per_class": {
            lbl: {
                "precision": round(float(report[lbl]["precision"]), 4),
                "recall": round(float(report[lbl]["recall"]), 4),
                "f1": round(float(report[lbl]["f1-score"]), 4),
                "support": int(report[lbl]["support"]),
            }
            for lbl in RISK_LABELS
        },
    }
    os.makedirs(os.path.dirname(EVAL_OUT), exist_ok=True)
    with open(EVAL_OUT, "w", encoding="utf-8") as f:
        json.dump(eval_payload, f, indent=2)
    print(f"Saved risk evaluation -> {EVAL_OUT} (Accuracy={acc}, Macro-F1={macro_f1})")


if __name__ == "__main__":
    main()
