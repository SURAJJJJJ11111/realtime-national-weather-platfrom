"""
Experiment 3: Credibility Verifier Evaluation
Outputs: results/verifier_eval.json

Protocol:
  - Uses ONLY REAL data: real ESP32 readings (stations.is_simulated = false)
    paired with real WeatherApiReading and per-city/day-of-year climatology.
  - Simulates fake reports by injecting offsets of 4-40 deg C
    (subtle <8, moderate <15, gross >=15) into real readings; half fake, half genuine.
  - Temporal train / validation / test split over 5 seeds.
  - Compares: climatology_deviation, climatology_zscore, api_range_check,
              cross_source_score, logistic_regression, gradient_boosting.
  - Threshold at 5% FPR chosen on validation.
  - Reports AUC, FPR, FNR, and recall by offset category (mean/std over seeds).
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sqlalchemy import create_engine, text

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ai-engine"))

from verification.climatology import get_city_doy_climatology

RESULTS_PATH = os.path.join(ROOT, "results", "verifier_eval.json")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://nwip:nwip_secret@localhost:5432/nwip_db")
SEEDS = [42, 43, 44, 45, 46]


def load_real_paired_readings() -> pd.DataFrame:
    engine = create_engine(DATABASE_URL)
    query = text("""
        SELECT sr.recorded_at, sr.temperature AS sensor_temp, sr.humidity AS sensor_hum,
               s.city, s.latitude, s.longitude
        FROM sensor_readings sr
        JOIN stations s ON s.id = sr.station_id
        WHERE s.is_simulated = false AND sr.temperature IS NOT NULL
        ORDER BY sr.recorded_at ASC
    """)
    with engine.connect() as conn:
        df = pd.read_sql(query, conn)
        if df.empty:
            return df
        api_df = pd.read_sql(
            text("SELECT recorded_at, temperature AS api_temp, latitude, longitude FROM weather_api_readings WHERE is_simulated = false AND temperature IS NOT NULL ORDER BY recorded_at ASC"),
            conn,
        )

    if api_df.empty:
        df["api_temp"] = np.nan
    else:
        df = pd.merge_asof(
            df.sort_values("recorded_at"),
            api_df[["recorded_at", "api_temp"]].sort_values("recorded_at"),
            on="recorded_at",
            direction="nearest",
            tolerance=pd.Timedelta("2h"),
        )

    clim_means, clim_stds, clim_mins, clim_maxs = [], [], [], []
    for _, row in df.iterrows():
        c = get_city_doy_climatology(row["city"], row["recorded_at"])
        clim_means.append(c["mean"] if c else np.nan)
        clim_stds.append(max(c["std"], 1.0) if c else np.nan)
        clim_mins.append(c["min"] if c else np.nan)
        clim_maxs.append(c["max"] if c else np.nan)

    df["clim_mean"] = clim_means
    df["clim_std"] = clim_stds
    df["clim_min"] = clim_mins
    df["clim_max"] = clim_maxs
    return df.dropna(subset=["api_temp", "clim_mean"]).reset_index(drop=True)


def build_dataset(df: pd.DataFrame, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    n = len(df)
    # Half genuine (label=0 for fake-detection score -> higher = more likely fake), half fake (label=1)
    fake_mask = np.zeros(n, dtype=int)
    fake_idx = rng.choice(n, size=n // 2, replace=False)
    fake_mask[fake_idx] = 1

    offsets = np.zeros(n, dtype=float)
    cats = np.array(["genuine"] * n, dtype=object)
    for idx in fake_idx:
        mag = rng.uniform(4.0, 40.0)
        sign = rng.choice([-1.0, 1.0])
        offsets[idx] = sign * mag
        if mag < 8.0:
            cats[idx] = "subtle"
        elif mag < 15.0:
            cats[idx] = "moderate"
        else:
            cats[idx] = "gross"

    out = df.copy()
    out["reported_temp"] = out["sensor_temp"] + offsets
    out["is_fake"] = fake_mask
    out["offset_cat"] = cats
    out["clim_dev"] = (out["reported_temp"] - out["clim_mean"]).abs()
    out["clim_z"] = out["clim_dev"] / out["clim_std"]
    out["api_range_dev"] = np.maximum(0.0, np.maximum(out["clim_min"] - 5.0 - out["reported_temp"], out["reported_temp"] - (out["clim_max"] + 5.0)))
    out["api_delta"] = (out["reported_temp"] - out["api_temp"]).abs()
    out["cross_source_score"] = 0.5 * out["api_delta"] + 0.5 * out["clim_dev"]
    return out


def eval_scores(y_true, scores, val_y, val_scores, cats):
    # Threshold at 5% FPR on validation genuine samples (y == 0)
    val_gen = val_scores[val_y == 0]
    thresh = float(np.quantile(val_gen, 0.95))
    preds = (scores >= thresh).astype(int)

    fp = int(((preds == 1) & (y_true == 0)).sum())
    tn = int(((preds == 0) & (y_true == 0)).sum())
    fn = int(((preds == 0) & (y_true == 1)).sum())
    tp = int(((preds == 1) & (y_true == 1)).sum())

    fpr = fp / max(fp + tn, 1)
    fnr = fn / max(fn + tp, 1)
    auc_val = float(roc_auc_score(y_true, scores))

    recall_by_cat = {}
    for cat in ["subtle", "moderate", "gross"]:
        mask = cats == cat
        recall_by_cat[cat] = float((preds[mask] == 1).mean()) if mask.any() else None

    return {"auc": auc_val, "fpr": fpr, "fnr": fnr, "recall_by_cat": recall_by_cat}


def main():
    df = load_real_paired_readings()
    if len(df) < 50:
        print(
            f"ERROR: Found only {len(df)} real (is_simulated=false) paired readings in DB. "
            "Complete Phase 4 real ESP32 logging first. Exiting without fabricating results.",
            file=sys.stderr,
        )
        sys.exit(2)

    features = ["clim_dev", "clim_z", "api_range_dev", "api_delta", "cross_source_score"]
    methods = ["climatology_deviation", "climatology_zscore", "api_range_check", "cross_source_score", "logistic_regression", "gradient_boosting"]
    agg = {m: [] for m in methods}

    for seed in SEEDS:
        ds = build_dataset(df, seed)
        n = len(ds)
        i1, i2 = int(0.6 * n), int(0.8 * n)
        tr, va, te = ds.iloc[:i1], ds.iloc[i1:i2], ds.iloc[i2:]

        lr = LogisticRegression(random_state=seed, max_iter=1000).fit(tr[features], tr["is_fake"])
        gb = GradientBoostingClassifier(random_state=seed).fit(tr[features], tr["is_fake"])

        score_map_va = {
            "climatology_deviation": va["clim_dev"].to_numpy(),
            "climatology_zscore": va["clim_z"].to_numpy(),
            "api_range_check": va["api_range_dev"].to_numpy(),
            "cross_source_score": va["cross_source_score"].to_numpy(),
            "logistic_regression": lr.predict_proba(va[features])[:, 1],
            "gradient_boosting": gb.predict_proba(va[features])[:, 1],
        }
        score_map_te = {
            "climatology_deviation": te["clim_dev"].to_numpy(),
            "climatology_zscore": te["clim_z"].to_numpy(),
            "api_range_check": te["api_range_dev"].to_numpy(),
            "cross_source_score": te["cross_source_score"].to_numpy(),
            "logistic_regression": lr.predict_proba(te[features])[:, 1],
            "gradient_boosting": gb.predict_proba(te[features])[:, 1],
        }
        for m in methods:
            agg[m].append(eval_scores(te["is_fake"].to_numpy(), score_map_te[m], va["is_fake"].to_numpy(), score_map_va[m], te["offset_cat"].to_numpy()))

    summary = {}
    for m, runs in agg.items():
        summary[m] = {
            "auc_mean": round(float(np.mean([r["auc"] for r in runs])), 4),
            "auc_std": round(float(np.std([r["auc"] for r in runs])), 4),
            "fpr_mean": round(float(np.mean([r["fpr"] for r in runs])), 4),
            "fnr_mean": round(float(np.mean([r["fnr"] for r in runs])), 4),
            "recall_by_offset": {
                cat: round(float(np.mean([r["recall_by_cat"][cat] for r in runs if r["recall_by_cat"][cat] is not None])), 4)
                for cat in ["subtle", "moderate", "gross"]
            },
        }

    output = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "n_real_readings": len(df),
        "seeds": SEEDS,
        "methods": summary,
    }
    os.makedirs(os.path.dirname(RESULTS_PATH), exist_ok=True)
    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)
    print(f"Wrote {RESULTS_PATH}")


if __name__ == "__main__":
    main()
