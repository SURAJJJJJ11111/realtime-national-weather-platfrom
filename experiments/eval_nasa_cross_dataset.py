"""
Cross-Dataset ML Validation & Verifier Ablation Study (Open-Meteo vs NASA POWER)

Outputs:
  - results/nasa_cross_dataset_eval.json
  - results/nasa_ablation_eval.json
  - results/figures/nasa_power/*.png

Experimental Protocol (Zero Data Leakage):
  - Chronological splits across 2015-2024:
      Train      : 2015-01-01 .. 2020-12-31 (6 years)
      Validation : 2021-01-01 .. 2022-12-31 (2 years) -> threshold tuning ONLY (5% FPR on genuine)
      Test       : 2023-01-01 .. 2024-12-31 (2 years) -> strictly held-out evaluation
  - Per-city, day-of-year climatology (mean, std, min, max) is computed STRICTLY
    from the Train period (2015-2020).
  - Anomaly labels are SYNTHETICALLY GENERATED (50% genuine, 50% perturbed with
    uniform offsets in [4, 40] deg C across subtle [4,8), moderate [8,15), gross [15,40]
    over 5 seeds: 42..46) and are NOT real citizen misinformation.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ai-engine"))

from verification.verifier import compute_credibility  # noqa: E402

OM_CSV = os.path.join(ROOT, "experiments", "data", "open_meteo_dataset.csv")
NASA_CSV = os.path.join(ROOT, "experiments", "data", "nasa_power_dataset.csv")
SUMMARY_JSON = os.path.join(ROOT, "results", "nasa_dataset_summary.json")
CROSS_OUT = os.path.join(ROOT, "results", "nasa_cross_dataset_eval.json")
ABLATION_OUT = os.path.join(ROOT, "results", "nasa_ablation_eval.json")
FIG_DIR = os.path.join(ROOT, "results", "figures", "nasa_power")

SEEDS = [42, 43, 44, 45, 46]
TRAIN_END = "2020-12-31"
VAL_END = "2022-12-31"

FEATURES = ["clim_dev", "clim_z", "daily_range_dev", "diurnal_range", "humidity_pct"]
MODELS = [
    "historical_climatology",
    "zscore_anomaly",
    "daily_temp_range",
    "logistic_regression",
    "gradient_boosting",
]
MODEL_LABELS = {
    "historical_climatology": "Historical Climatology",
    "zscore_anomaly": "Z-Score Anomaly",
    "daily_temp_range": "Daily Temp Range",
    "logistic_regression": "Logistic Regression",
    "gradient_boosting": "Gradient Boosting",
}


def compute_train_climatology(train_df: pd.DataFrame) -> dict[tuple[str, int], dict[str, float]]:
    """Compute per-(city, doy) climatology strictly from the training period."""
    df = train_df.copy()
    df["doy"] = pd.to_datetime(df["date"]).dt.dayofyear
    clim: dict[tuple[str, int], dict[str, float]] = {}
    for (city, doy), grp in df.groupby(["city", "doy"]):
        arr = grp["temp_mean_c"].dropna().to_numpy(dtype=float)
        tmin = grp["temp_min_c"].dropna().to_numpy(dtype=float)
        tmax = grp["temp_max_c"].dropna().to_numpy(dtype=float)
        clim[(str(city), int(doy))] = {
            "mean": float(np.mean(arr)),
            "std": max(float(np.std(arr)), 1.0),
            "min": float(np.min(tmin)) if len(tmin) else float(np.min(arr)),
            "max": float(np.max(tmax)) if len(tmax) else float(np.max(arr)),
        }
    return clim


def attach_climatology(df: pd.DataFrame, clim: dict[tuple[str, int], dict[str, float]], prefix: str = "") -> pd.DataFrame:
    df = df.copy()
    doys = pd.to_datetime(df["date"]).dt.dayofyear.to_numpy()
    cities = df["city"].to_numpy()
    means, stds, mins, maxs = [], [], [], []
    for city, doy in zip(cities, doys):
        entry = clim.get((str(city), int(doy)))
        if entry is None:
            means.append(np.nan)
            stds.append(np.nan)
            mins.append(np.nan)
            maxs.append(np.nan)
        else:
            means.append(entry["mean"])
            stds.append(entry["std"])
            mins.append(entry["min"])
            maxs.append(entry["max"])
    df[f"{prefix}clim_mean"] = means
    df[f"{prefix}clim_std"] = stds
    df[f"{prefix}clim_min"] = mins
    df[f"{prefix}clim_max"] = maxs
    return df.dropna(subset=[f"{prefix}clim_mean", "temp_mean_c", "humidity_pct"]).reset_index(drop=True)


def inject_synthetic_anomalies(df: pd.DataFrame, seed: int) -> pd.DataFrame:
    """
    Inject synthetic temperature perturbations into 50% of records.
    Returns DataFrame with is_anomaly (0/1), offset_cat, and derived features.
    """
    rng = np.random.default_rng(seed)
    n = len(df)
    is_anom = np.zeros(n, dtype=int)
    anom_idx = rng.choice(n, size=n // 2, replace=False)
    is_anom[anom_idx] = 1

    offsets = np.zeros(n, dtype=float)
    cats = np.array(["genuine"] * n, dtype=object)
    for idx in anom_idx:
        mag = float(rng.uniform(4.0, 40.0))
        sign = float(rng.choice([-1.0, 1.0]))
        offsets[idx] = sign * mag
        if mag < 8.0:
            cats[idx] = "subtle"
        elif mag < 15.0:
            cats[idx] = "moderate"
        else:
            cats[idx] = "gross"

    out = df.copy()
    out["reported_temp"] = out["temp_mean_c"] + offsets
    out["is_anomaly"] = is_anom
    out["offset_cat"] = cats
    out["clim_dev"] = (out["reported_temp"] - out["clim_mean"]).abs()
    out["clim_z"] = out["clim_dev"] / out["clim_std"]
    out["daily_range_dev"] = np.maximum(
        0.0,
        np.maximum(
            out["clim_min"] - 5.0 - out["reported_temp"],
            out["reported_temp"] - (out["clim_max"] + 5.0),
        ),
    )
    out["diurnal_range"] = (out["temp_max_c"] - out["temp_min_c"]).abs()
    return out


def split_chronological(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    tr = df[df["date"] <= TRAIN_END].copy()
    va = df[(df["date"] > TRAIN_END) & (df["date"] <= VAL_END)].copy()
    te = df[df["date"] > VAL_END].copy()
    return tr, va, te


def evaluate_predictions(
    y_true: np.ndarray,
    te_scores: np.ndarray,
    va_y: np.ndarray,
    va_scores: np.ndarray,
    cats: np.ndarray,
) -> dict[str, Any]:
    """Tune threshold at 5% FPR on validation genuine samples, then evaluate on test."""
    va_genuine = va_scores[va_y == 0]
    thresh = float(np.quantile(va_genuine, 0.95))
    preds = (te_scores > thresh).astype(int) if thresh <= 0.0 else (te_scores >= thresh).astype(int)

    cm = confusion_matrix(y_true, preds, labels=[0, 1])
    tn, fp, fn, tp = int(cm[0, 0]), int(cm[0, 1]), int(cm[1, 0]), int(cm[1, 1])

    recall_by_cat = {}
    for cat in ["subtle", "moderate", "gross"]:
        mask = cats == cat
        recall_by_cat[cat] = float((preds[mask] == 1).mean()) if mask.any() else None

    return {
        "threshold": thresh,
        "accuracy": float(accuracy_score(y_true, preds)),
        "precision": float(precision_score(y_true, preds, zero_division=0)),
        "recall": float(recall_score(y_true, preds, zero_division=0)),
        "macro_f1": float(f1_score(y_true, preds, average="macro", zero_division=0)),
        "roc_auc": float(roc_auc_score(y_true, te_scores)),
        "pr_auc": float(average_precision_score(y_true, te_scores)),
        "fpr": fp / max(fp + tn, 1),
        "fnr": fn / max(fn + tp, 1),
        "confusion_matrix": [[tn, fp], [fn, tp]],
        "recall_by_offset": recall_by_cat,
    }


def aggregate_runs(runs: list[dict[str, Any]]) -> dict[str, Any]:
    scalar_keys = ["accuracy", "precision", "recall", "macro_f1", "roc_auc", "pr_auc", "fpr", "fnr"]
    out: dict[str, Any] = {}
    for k in scalar_keys:
        vals = [r[k] for r in runs]
        out[f"{k}_mean"] = round(float(np.mean(vals)), 4)
        out[f"{k}_std"] = round(float(np.std(vals)), 4)

    cm_sum = np.sum([np.array(r["confusion_matrix"]) for r in runs], axis=0)
    out["confusion_matrix_mean"] = np.round(cm_sum / len(runs), 1).tolist()
    out["recall_by_offset"] = {
        cat: round(
            float(np.mean([r["recall_by_offset"][cat] for r in runs if r["recall_by_offset"][cat] is not None])),
            4,
        )
        for cat in ["subtle", "moderate", "gross"]
    }
    return out


def run_regime(
    train_raw: pd.DataFrame,
    test_raw: pd.DataFrame,
    save_curves_seed: int | None = None,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """
    Run 5-seed chronological train -> val -> test evaluation for a given train_raw and test_raw.
    """
    tr_base, va_base, _ = split_chronological(train_raw)
    _, _, te_base = split_chronological(test_raw)

    clim_train = compute_train_climatology(tr_base)
    tr_clim = attach_climatology(tr_base, clim_train)
    va_clim = attach_climatology(va_base, clim_train)
    te_clim = attach_climatology(te_base, clim_train)

    agg: dict[str, list[dict[str, Any]]] = {m: [] for m in MODELS}
    curve_data: dict[str, Any] | None = None

    for seed in SEEDS:
        tr = inject_synthetic_anomalies(tr_clim, seed)
        va = inject_synthetic_anomalies(va_clim, seed + 100)
        te = inject_synthetic_anomalies(te_clim, seed + 200)

        lr = LogisticRegression(random_state=seed, max_iter=1000).fit(tr[FEATURES], tr["is_anomaly"])
        gb = GradientBoostingClassifier(random_state=seed, n_estimators=100, max_depth=3).fit(
            tr[FEATURES], tr["is_anomaly"]
        )

        va_map = {
            "historical_climatology": va["clim_dev"].to_numpy(),
            "zscore_anomaly": va["clim_z"].to_numpy(),
            "daily_temp_range": va["daily_range_dev"].to_numpy(),
            "logistic_regression": lr.predict_proba(va[FEATURES])[:, 1],
            "gradient_boosting": gb.predict_proba(va[FEATURES])[:, 1],
        }
        te_map = {
            "historical_climatology": te["clim_dev"].to_numpy(),
            "zscore_anomaly": te["clim_z"].to_numpy(),
            "daily_temp_range": te["daily_range_dev"].to_numpy(),
            "logistic_regression": lr.predict_proba(te[FEATURES])[:, 1],
            "gradient_boosting": gb.predict_proba(te[FEATURES])[:, 1],
        }

        for m in MODELS:
            res = evaluate_predictions(
                te["is_anomaly"].to_numpy(),
                te_map[m],
                va["is_anomaly"].to_numpy(),
                va_map[m],
                te["offset_cat"].to_numpy(),
            )
            agg[m].append(res)

        if save_curves_seed is not None and seed == save_curves_seed:
            y_te = te["is_anomaly"].to_numpy()
            curve_data = {"y_true": y_te, "models": {}}
            for m in MODELS:
                fpr_arr, tpr_arr, _ = roc_curve(y_te, te_map[m])
                prec_arr, rec_arr, _ = precision_recall_curve(y_te, te_map[m])
                curve_data["models"][m] = {
                    "fpr": fpr_arr,
                    "tpr": tpr_arr,
                    "precision": prec_arr,
                    "recall": rec_arr,
                    "roc_auc": float(roc_auc_score(y_te, te_map[m])),
                    "pr_auc": float(average_precision_score(y_te, te_map[m])),
                    "cm": agg[m][-1]["confusion_matrix"],
                }

    summary = {m: aggregate_runs(runs) for m, runs in agg.items()}
    return summary, curve_data


def run_ablation_study(om_df: pd.DataFrame, nasa_df: pd.DataFrame) -> dict[str, Any]:
    """
    Evaluate ai-engine/verification/verifier.py with and without NASA POWER climatology
    on the held-out 2023-2024 period, using 2015-2020 climatology and 2021-2022 validation.
    """
    om_tr, om_va, om_te = split_chronological(om_df)
    na_tr, _, _ = split_chronological(nasa_df)

    om_clim = compute_train_climatology(om_tr)
    na_clim = compute_train_climatology(na_tr)

    # Pair Open-Meteo and NASA POWER on validation and test dates
    va_merged = pd.merge(
        attach_climatology(om_va, om_clim, prefix="om_"),
        nasa_df[["city", "date", "temp_mean_c"]].rename(columns={"temp_mean_c": "nasa_obs_temp"}),
        on=["city", "date"],
        how="inner",
    )
    va_merged = attach_climatology(va_merged, na_clim, prefix="na_")

    te_merged = pd.merge(
        attach_climatology(om_te, om_clim, prefix="om_"),
        nasa_df[["city", "date", "temp_mean_c"]].rename(columns={"temp_mean_c": "nasa_obs_temp"}),
        on=["city", "date"],
        how="inner",
    )
    te_merged = attach_climatology(te_merged, na_clim, prefix="na_")

    # Subsample deterministically to 2,000 validation + 2,000 test records per seed for fast, exact verifier runs
    configs = [
        "without_nasa_open_meteo_only",
        "nasa_power_only",
        "with_nasa_multi_source",
    ]
    agg: dict[str, list[dict[str, Any]]] = {c: [] for c in configs}

    for seed in SEEDS:
        rng = np.random.default_rng(seed)
        va_sub = va_merged.sample(n=min(2000, len(va_merged)), random_state=seed).reset_index(drop=True)
        te_sub = te_merged.sample(n=min(2000, len(te_merged)), random_state=seed + 1).reset_index(drop=True)

        def _score_df(sub_df: pd.DataFrame, s: int) -> tuple[np.ndarray, np.ndarray, dict[str, np.ndarray]]:
            r_local = np.random.default_rng(s)
            n = len(sub_df)
            is_anom = np.zeros(n, dtype=int)
            anom_idx = r_local.choice(n, size=n // 2, replace=False)
            is_anom[anom_idx] = 1
            offsets = np.zeros(n, dtype=float)
            cats = np.array(["genuine"] * n, dtype=object)
            for idx in anom_idx:
                mag = float(r_local.uniform(4.0, 40.0))
                offsets[idx] = float(r_local.choice([-1.0, 1.0])) * mag
                cats[idx] = "subtle" if mag < 8.0 else ("moderate" if mag < 15.0 else "gross")

            scores: dict[str, list[float]] = {c: [] for c in configs}
            for row, off in zip(sub_df.itertuples(index=False), offsets):
                rep_temp = float(row.temp_mean_c) + float(off)
                desc = f"Daily weather observation in {row.city}, temperature {rep_temp:.1f} C."
                # 1. Open-Meteo climatology only
                r_om = compute_credibility(
                    description=desc,
                    declared_lat=float(row.latitude),
                    declared_lon=float(row.longitude),
                    state=str(row.state),
                    reported_temp=rep_temp,
                    climatology_mean=float(row.om_clim_mean),
                    climatology_std=float(row.om_clim_std),
                    daily_temp_min=float(row.om_clim_min),
                    daily_temp_max=float(row.om_clim_max),
                )
                scores["without_nasa_open_meteo_only"].append(1.0 - r_om.physical_plausibility_score)

                # 2. NASA POWER climatology only
                r_na = compute_credibility(
                    description=desc,
                    declared_lat=float(row.latitude),
                    declared_lon=float(row.longitude),
                    state=str(row.state),
                    reported_temp=rep_temp,
                    nasa_climatology_mean=float(row.na_clim_mean),
                    nasa_climatology_std=float(row.na_clim_std),
                    nasa_daily_temp_min=float(row.na_clim_min),
                    nasa_daily_temp_max=float(row.na_clim_max),
                )
                scores["nasa_power_only"].append(1.0 - r_na.physical_plausibility_score)

                # 3. Multi-source (Open-Meteo + NASA POWER climatology)
                r_both = compute_credibility(
                    description=desc,
                    declared_lat=float(row.latitude),
                    declared_lon=float(row.longitude),
                    state=str(row.state),
                    reported_temp=rep_temp,
                    climatology_mean=float(row.om_clim_mean),
                    climatology_std=float(row.om_clim_std),
                    daily_temp_min=float(row.om_clim_min),
                    daily_temp_max=float(row.om_clim_max),
                    nasa_climatology_mean=float(row.na_clim_mean),
                    nasa_climatology_std=float(row.na_clim_std),
                    nasa_daily_temp_min=float(row.na_clim_min),
                    nasa_daily_temp_max=float(row.na_clim_max),
                )
                scores["with_nasa_multi_source"].append(1.0 - r_both.physical_plausibility_score)

            return is_anom, cats, {k: np.asarray(v, dtype=float) for k, v in scores.items()}

        va_y, _, va_scores = _score_df(va_sub, seed + 500)
        te_y, te_cats, te_scores = _score_df(te_sub, seed + 900)
        for cfg in configs:
            agg[cfg].append(evaluate_predictions(te_y, te_scores[cfg], va_y, va_scores[cfg], te_cats))

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "protocol": {
            "train_climatology_period": "2015-01-01 to 2020-12-31",
            "validation_period": "2021-01-01 to 2022-12-31",
            "test_period": "2023-01-01 to 2024-12-31",
            "n_validation_per_seed": min(2000, len(va_merged)),
            "n_test_per_seed": min(2000, len(te_merged)),
            "seeds": SEEDS,
            "anomaly_labeling": "Synthetic perturbations [4, 40] deg C on 50% of records (NOT real citizen misinformation).",
        },
        "configurations": {cfg: aggregate_runs(runs) for cfg, runs in agg.items()},
    }


def generate_ieee_figures(
    om_df: pd.DataFrame,
    nasa_df: pd.DataFrame,
    summary_data: dict[str, Any],
    cross_results: dict[str, Any],
    ablation_results: dict[str, Any],
    om_curves: dict[str, Any],
    nasa_curves: dict[str, Any],
) -> None:
    os.makedirs(FIG_DIR, exist_ok=True)
    plt.rcParams.update({
        "font.size": 10,
        "axes.titlesize": 11,
        "axes.labelsize": 10,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "legend.fontsize": 8.5,
        "figure.dpi": 300,
    })

    # Fig 1: Dataset comparison (city-wise Temp MAE & Pearson r)
    per_city = summary_data.get("cross_source_comparison", {}).get("per_city_metrics", {})
    if per_city:
        cities = sorted(per_city.keys())
        maes = [per_city[c]["temp_mae_c"] for c in cities]
        corrs = [per_city[c]["temp_pearson_r"] for c in cities]
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2))
        ax1.barh(cities, maes, color="#1d4ed8", alpha=0.85)
        ax1.set_xlabel("Mean Absolute Error (°C)")
        ax1.set_title("Daily Mean Temp MAE (NASA POWER vs Open-Meteo)")
        ax1.grid(axis="x", linestyle="--", alpha=0.4)

        ax2.barh(cities, corrs, color="#0f766e", alpha=0.85)
        ax2.set_xlabel("Pearson Correlation (r)")
        ax2.set_xlim(min(0.7, min(corrs) - 0.05), 1.0)
        ax2.set_title("Daily Mean Temp Correlation by City (2015–2024)")
        ax2.grid(axis="x", linestyle="--", alpha=0.4)
        fig.tight_layout()
        fig.savefig(os.path.join(FIG_DIR, "fig1_dataset_comparison.png"), dpi=300)
        plt.close(fig)

    # Fig 2: Model Performance Comparison (Macro-F1 & ROC-AUC on OM and NASA)
    om_res = cross_results["experiments"]["open_meteo_to_open_meteo"]
    na_res = cross_results["experiments"]["nasa_power_to_nasa_power"]
    x = np.arange(len(MODELS))
    w = 0.36
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.3))
    ax1.bar(x - w / 2, [om_res[m]["macro_f1_mean"] for m in MODELS], w,
            yerr=[om_res[m]["macro_f1_std"] for m in MODELS], capsize=3, label="Open-Meteo", color="#1d4ed8")
    ax1.bar(x + w / 2, [na_res[m]["macro_f1_mean"] for m in MODELS], w,
            yerr=[na_res[m]["macro_f1_std"] for m in MODELS], capsize=3, label="NASA POWER", color="#d97706")
    ax1.set_xticks(x)
    ax1.set_xticklabels([MODEL_LABELS[m] for m in MODELS], rotation=20, ha="right")
    ax1.set_ylim(0, 1.08)
    ax1.set_ylabel("Macro-F1")
    ax1.set_title("Model Macro-F1 (2023–2024 Held-Out Test)")
    ax1.legend()
    ax1.grid(axis="y", linestyle="--", alpha=0.4)

    ax2.bar(x - w / 2, [om_res[m]["roc_auc_mean"] for m in MODELS], w,
            yerr=[om_res[m]["roc_auc_std"] for m in MODELS], capsize=3, label="Open-Meteo", color="#1d4ed8")
    ax2.bar(x + w / 2, [na_res[m]["roc_auc_mean"] for m in MODELS], w,
            yerr=[na_res[m]["roc_auc_std"] for m in MODELS], capsize=3, label="NASA POWER", color="#d97706")
    ax2.set_xticks(x)
    ax2.set_xticklabels([MODEL_LABELS[m] for m in MODELS], rotation=20, ha="right")
    ax2.set_ylim(0.4, 1.08)
    ax2.set_ylabel("ROC-AUC")
    ax2.set_title("Model ROC-AUC (2023–2024 Held-Out Test)")
    ax2.legend()
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "fig2_model_performance.png"), dpi=300)
    plt.close(fig)

    # Fig 3: ROC & Precision-Recall Curves (NASA POWER & Open-Meteo)
    fig, axes = plt.subplots(2, 2, figsize=(10.5, 8.2))
    for row_idx, (title_prefix, curves) in enumerate([("Open-Meteo", om_curves), ("NASA POWER", nasa_curves)]):
        ax_roc, ax_pr = axes[row_idx]
        for m in MODELS:
            c = curves["models"][m]
            ax_roc.plot(c["fpr"], c["tpr"], label=f"{MODEL_LABELS[m]} (AUC={c['roc_auc']:.3f})")
            ax_pr.plot(c["recall"], c["precision"], label=f"{MODEL_LABELS[m]} (AP={c['pr_auc']:.3f})")
        ax_roc.plot([0, 1], [0, 1], "k--", alpha=0.4)
        ax_roc.set_title(f"{title_prefix} — ROC Curves")
        ax_roc.set_xlabel("False Positive Rate")
        ax_roc.set_ylabel("True Positive Rate")
        ax_roc.legend(loc="lower right", fontsize=7.5)
        ax_roc.grid(alpha=0.3)

        ax_pr.set_title(f"{title_prefix} — Precision-Recall Curves")
        ax_pr.set_xlabel("Recall")
        ax_pr.set_ylabel("Precision")
        ax_pr.legend(loc="lower left", fontsize=7.5)
        ax_pr.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "fig3_roc_pr_curves.png"), dpi=300)
    plt.close(fig)

    # Fig 4: Confusion Matrices (Gradient Boosting vs Historical Climatology on NASA POWER)
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.8))
    for ax, m in zip(axes, ["historical_climatology", "gradient_boosting"]):
        cm = np.array(nasa_curves["models"][m]["cm"])
        im = ax.imshow(cm, cmap="Blues")
        ax.set_xticks([0, 1])
        ax.set_yticks([0, 1])
        ax.set_xticklabels(["Genuine", "Anomaly"])
        ax.set_yticklabels(["Genuine", "Anomaly"])
        ax.set_xlabel("Predicted")
        ax.set_ylabel("Actual")
        ax.set_title(f"NASA POWER: {MODEL_LABELS[m]}")
        for i in range(2):
            for j in range(2):
                ax.text(j, i, f"{cm[i, j]:,}", ha="center", va="center",
                        color="white" if cm[i, j] > cm.max() / 2 else "black", fontweight="bold")
        fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "fig4_confusion_matrices.png"), dpi=300)
    plt.close(fig)

    # Fig 5: Cross-Dataset Generalization Matrix (Gradient Boosting & Logistic Regression Macro-F1)
    regimes = [
        ("OM -> OM", "open_meteo_to_open_meteo"),
        ("NASA -> NASA", "nasa_power_to_nasa_power"),
        ("OM -> NASA", "open_meteo_to_nasa_power"),
        ("NASA -> OM", "nasa_power_to_open_meteo"),
        ("Combined -> OM", "combined_to_open_meteo"),
        ("Combined -> NASA", "combined_to_nasa_power"),
    ]
    fig, ax = plt.subplots(figsize=(9.5, 4.2))
    rx = np.arange(len(regimes))
    bw = 0.25
    for idx, (m, col) in enumerate([
        ("zscore_anomaly", "#64748b"),
        ("logistic_regression", "#0f766e"),
        ("gradient_boosting", "#1d4ed8"),
    ]):
        vals = [cross_results["experiments"][rkey][m]["macro_f1_mean"] for _, rkey in regimes]
        errs = [cross_results["experiments"][rkey][m]["macro_f1_std"] for _, rkey in regimes]
        ax.bar(rx + (idx - 1) * bw, vals, bw, yerr=errs, capsize=2.5, label=MODEL_LABELS[m], color=col)
    ax.set_xticks(rx)
    ax.set_xticklabels([r[0] for r in regimes])
    ax.set_ylim(0.5, 1.05)
    ax.set_ylabel("Macro-F1")
    ax.set_title("Cross-Dataset Generalization Across Training/Testing Regimes")
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "fig5_cross_dataset_generalization.png"), dpi=300)
    plt.close(fig)

    # Fig 6: Ablation Study
    cfgs = ["without_nasa_open_meteo_only", "nasa_power_only", "with_nasa_multi_source"]
    cfg_labels = ["Open-Meteo Only\n(Baseline)", "NASA POWER Only", "Multi-Source\n(OM + NASA POWER)"]
    c_x = np.arange(len(cfgs))
    fig, ax = plt.subplots(figsize=(8.0, 4.2))
    f1s = [ablation_results["configurations"][c]["macro_f1_mean"] for c in cfgs]
    f1e = [ablation_results["configurations"][c]["macro_f1_std"] for c in cfgs]
    aucs = [ablation_results["configurations"][c]["roc_auc_mean"] for c in cfgs]
    auce = [ablation_results["configurations"][c]["roc_auc_std"] for c in cfgs]
    ax.bar(c_x - 0.18, f1s, 0.35, yerr=f1e, capsize=3, label="Macro-F1", color="#1d4ed8")
    ax.bar(c_x + 0.18, aucs, 0.35, yerr=auce, capsize=3, label="ROC-AUC", color="#0f766e")
    ax.set_xticks(c_x)
    ax.set_xticklabels(cfg_labels)
    ax.set_ylim(0.4, 1.05)
    ax.set_ylabel("Score")
    ax.set_title("Credibility Verifier Ablation: Impact of NASA POWER Climatology")
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "fig6_ablation_study.png"), dpi=300)
    plt.close(fig)

    # Fig 7: Historical Weather Comparison (Monthly climatology for Delhi, Mumbai, Chennai, Guwahati)
    rep_cities = ["Delhi", "Mumbai", "Chennai", "Guwahati"]
    om_m = om_df[om_df["city"].isin(rep_cities)].copy()
    na_m = nasa_df[nasa_df["city"].isin(rep_cities)].copy()
    om_m["month"] = pd.to_datetime(om_m["date"]).dt.month
    na_m["month"] = pd.to_datetime(na_m["date"]).dt.month

    fig, axes = plt.subplots(2, 2, figsize=(10.5, 7.2), sharex=True)
    for ax, city in zip(axes.flat, rep_cities):
        o_grp = om_m[om_m["city"] == city].groupby("month")["temp_mean_c"].mean()
        n_grp = na_m[na_m["city"] == city].groupby("month")["temp_mean_c"].mean()
        ax.plot(o_grp.index, o_grp.values, marker="o", label="Open-Meteo", color="#1d4ed8")
        ax.plot(n_grp.index, n_grp.values, marker="s", linestyle="--", label="NASA POWER", color="#d97706")
        ax.set_title(f"{city} — Monthly Mean Temperature (2015–2024)")
        ax.set_ylabel("Temperature (°C)")
        ax.set_xticks(range(1, 13))
        ax.grid(alpha=0.3)
        ax.legend()
    axes[1, 0].set_xlabel("Month")
    axes[1, 1].set_xlabel("Month")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "fig7_historical_weather_comparison.png"), dpi=300)
    plt.close(fig)


def main() -> None:
    if not os.path.exists(NASA_CSV) or not os.path.exists(OM_CSV):
        print("ERROR: Run experiments/fetch_nasa_power.py first to generate datasets.", file=sys.stderr)
        sys.exit(2)

    om_df = pd.read_csv(OM_CSV)
    nasa_df = pd.read_csv(NASA_CSV)
    combined_df = pd.concat([om_df, nasa_df], ignore_index=True).sort_values(["date", "city", "source"]).reset_index(drop=True)

    print("1/5 Running Open-Meteo -> Open-Meteo...")
    om_to_om, om_curves = run_regime(om_df, om_df, save_curves_seed=SEEDS[0])
    print("2/5 Running NASA POWER -> NASA POWER...")
    nasa_to_nasa, nasa_curves = run_regime(nasa_df, nasa_df, save_curves_seed=SEEDS[0])
    print("3/5 Running Open-Meteo -> NASA POWER...")
    om_to_nasa, _ = run_regime(om_df, nasa_df)
    print("4/5 Running NASA POWER -> Open-Meteo...")
    nasa_to_om, _ = run_regime(nasa_df, om_df)
    print("5/5 Running Combined training -> Open-Meteo, NASA POWER, Combined...")
    comb_to_om, _ = run_regime(combined_df, om_df)
    comb_to_nasa, _ = run_regime(combined_df, nasa_df)
    comb_to_comb, _ = run_regime(combined_df, combined_df)

    cross_output = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "protocol": {
            "chronological_split": {
                "train": "2015-01-01 to 2020-12-31",
                "validation": "2021-01-01 to 2022-12-31",
                "test": "2023-01-01 to 2024-12-31",
            },
            "leakage_prevention": "Climatology statistics computed strictly from 2015-2020 train split; thresholds tuned at 5% FPR on 2021-2022 validation genuine samples.",
            "anomaly_labeling": "Synthetically generated uniform temperature perturbations [4, 40] deg C on 50% of records across 5 seeds (42-46). NOT real citizen misinformation.",
            "features": FEATURES,
            "seeds": SEEDS,
        },
        "experiments": {
            "open_meteo_to_open_meteo": om_to_om,
            "nasa_power_to_nasa_power": nasa_to_nasa,
            "open_meteo_to_nasa_power": om_to_nasa,
            "nasa_power_to_open_meteo": nasa_to_om,
            "combined_to_open_meteo": comb_to_om,
            "combined_to_nasa_power": comb_to_nasa,
            "combined_to_combined": comb_to_comb,
        },
    }
    with open(CROSS_OUT, "w", encoding="utf-8") as f:
        json.dump(cross_output, f, indent=2)
    print(f"Saved cross-dataset evaluation -> {CROSS_OUT}")

    print("Running Credibility Verifier Ablation Study...")
    ablation_output = run_ablation_study(om_df, nasa_df)
    with open(ABLATION_OUT, "w", encoding="utf-8") as f:
        json.dump(ablation_output, f, indent=2)
    print(f"Saved ablation evaluation -> {ABLATION_OUT}")

    summary_data = {}
    if os.path.exists(SUMMARY_JSON):
        with open(SUMMARY_JSON, "r", encoding="utf-8") as f:
            summary_data = json.load(f)

    print("Generating IEEE publication-quality figures...")
    generate_ieee_figures(om_df, nasa_df, summary_data, cross_output, ablation_output, om_curves, nasa_curves)
    print(f"Saved figures -> {FIG_DIR}")


if __name__ == "__main__":
    main()
