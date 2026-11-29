"""
Experiment 1: Weather / Disaster Message Classifier Evaluation
Outputs: results/classifier_eval.json

Dataset:
  disaster_messages.csv & disaster_categories.csv from
  https://raw.githubusercontent.com/prateeksawhney97/Disaster-Response-Pipeline/master/data/

Protocol:
  - Deduplicate messages.
  - Keep messages with exactly ONE of: floods, storm, cold, earthquake, fire
    plus 1,500 random messages with none ("no_hazard", seed=42).
  - Models: majority_class, keyword_rules, tfidf_naive_bayes, tfidf_linear_svc,
            tfidf_logistic_regression, char_ngram_linear_svc.
  - Test 1: Stratified 80/20 over 5 seeds (42..46) -> accuracy, macro-F1 (mean/std),
            best model confusion matrix, per-class recall.
  - Test 2: Genre shift (train on genre != 'news', test on genre == 'news').
  - Optional: Evaluate on real citizen reports if experiments/data/real_citizen_reports.csv exists.
  - Retrain production classifier on real dataset (+ real citizen reports if present)
    and save to ai-engine/trained_models/classifier_v1.joblib.
"""
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
import requests
from sklearn.calibration import CalibratedClassifierCV
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, recall_score
from sklearn.model_selection import StratifiedShuffleSplit
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "experiments", "data")
RESULTS_PATH = os.path.join(ROOT, "results", "classifier_eval.json")
MODEL_OUT_PATH = os.path.join(ROOT, "ai-engine", "trained_models", "classifier_v2_real.joblib")

BASE_URL = "https://raw.githubusercontent.com/prateeksawhney97/Disaster-Response-Pipeline/master/data"
MESSAGES_URL = f"{BASE_URL}/disaster_messages.csv"
CATEGORIES_URL = f"{BASE_URL}/disaster_categories.csv"

TARGET_CATS = ["floods", "storm", "cold", "earthquake", "fire"]
SEEDS = [42, 43, 44, 45, 46]


def _download_if_missing(url: str, dest: str) -> None:
    if os.path.exists(dest):
        return
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    print(f"Downloading {url} ...")
    r = requests.get(url, timeout=60)
    r.raise_for_status()
    with open(dest, "wb") as f:
        f.write(r.content)


def load_dataset() -> pd.DataFrame:
    msg_path = os.path.join(DATA_DIR, "disaster_messages.csv")
    cat_path = os.path.join(DATA_DIR, "disaster_categories.csv")
    _download_if_missing(MESSAGES_URL, msg_path)
    _download_if_missing(CATEGORIES_URL, cat_path)

    msgs = pd.read_csv(msg_path)
    cats = pd.read_csv(cat_path)
    df = msgs.merge(cats, on="id", how="inner")

    # Parse semicolon-separated categories (e.g. "related-1;request-0;...")
    first_row = df["categories"].iloc[0].split(";")
    cat_cols = [c.split("-")[0] for c in first_row]
    cat_matrix = df["categories"].str.split(";", expand=True)
    for idx, col in enumerate(cat_cols):
        df[col] = cat_matrix[idx].str.split("-").str[1].astype(int).clip(0, 1)

    # Deduplicate by normalized message text
    df["message"] = df["message"].astype(str).str.strip()
    df = df[df["message"].str.len() >= 5].drop_duplicates(subset=["message"]).reset_index(drop=True)

    # Filter: exactly one of TARGET_CATS, plus 1500 random with none ("no_hazard")
    target_sum = df[TARGET_CATS].sum(axis=1)
    single_mask = target_sum == 1
    none_mask = target_sum == 0

    df_single = df[single_mask].copy()
    df_single["label"] = df_single[TARGET_CATS].idxmax(axis=1)

    df_none = df[none_mask].sample(n=min(1500, int(none_mask.sum())), random_state=42).copy()
    df_none["label"] = "no_hazard"

    combined = pd.concat([df_single, df_none], ignore_index=True)
    return combined[["id", "message", "genre", "label"]].reset_index(drop=True)


KEYWORD_RULES = {
    "floods": re.compile(r"\b(flood|floods|flooding|inundat|submerged|waterlogged|deluge|river overflow)\b", re.I),
    "storm": re.compile(r"\b(storm|cyclone|hurricane|typhoon|tornado|thunderstorm|gale|heavy rain|wind)\b", re.I),
    "cold": re.compile(r"\b(cold|freeze|freezing|snow|blizzard|frost|hypothermia|ice|winter)\b", re.I),
    "earthquake": re.compile(r"\b(earthquake|quake|tremor|seismic|aftershock|richter|epicenter)\b", re.I),
    "fire": re.compile(r"\b(fire|wildfire|blaze|burning|smoke|flames|arson)\b", re.I),
}


def predict_keyword_rules(texts: list[str]) -> list[str]:
    preds = []
    for t in texts:
        matched = "no_hazard"
        for label, pat in KEYWORD_RULES.items():
            if pat.search(t):
                matched = label
                break
        preds.append(matched)
    return preds


def build_models(seed: int) -> dict:
    return {
        "majority_class": DummyClassifier(strategy="most_frequent"),
        "tfidf_naive_bayes": Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), max_features=20000, sublinear_tf=True)),
            ("clf", MultinomialNB(alpha=0.5)),
        ]),
        "tfidf_linear_svc": Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), max_features=20000, sublinear_tf=True)),
            ("clf", LinearSVC(class_weight="balanced", random_state=seed)),
        ]),
        "tfidf_logistic_regression": Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), max_features=20000, sublinear_tf=True)),
            ("clf", LogisticRegression(max_iter=1000, class_weight="balanced", random_state=seed)),
        ]),
        "char_ngram_linear_svc": Pipeline([
            ("tfidf", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), max_features=30000, sublinear_tf=True)),
            ("clf", LinearSVC(class_weight="balanced", random_state=seed)),
        ]),
    }


def evaluate_stratified(df: pd.DataFrame) -> dict:
    X = df["message"].tolist()
    y = df["label"].tolist()
    labels = sorted(df["label"].unique().tolist())

    model_names = ["majority_class", "keyword_rules", "tfidf_naive_bayes", "tfidf_linear_svc", "tfidf_logistic_regression", "char_ngram_linear_svc"]
    metrics = {m: {"acc": [], "macro_f1": [], "per_class_recall": []} for m in model_names}
    cms = {m: [] for m in model_names}

    splitter = StratifiedShuffleSplit(n_splits=len(SEEDS), test_size=0.2, random_state=SEEDS[0])
    for split_idx, (train_idx, test_idx) in enumerate(splitter.split(X, y)):
        seed = SEEDS[split_idx]
        X_train = [X[i] for i in train_idx]
        y_train = [y[i] for i in train_idx]
        X_test = [X[i] for i in test_idx]
        y_test = [y[i] for i in test_idx]

        # Keyword rules
        kw_preds = predict_keyword_rules(X_test)
        metrics["keyword_rules"]["acc"].append(accuracy_score(y_test, kw_preds))
        metrics["keyword_rules"]["macro_f1"].append(f1_score(y_test, kw_preds, average="macro", zero_division=0))
        metrics["keyword_rules"]["per_class_recall"].append(recall_score(y_test, kw_preds, labels=labels, average=None, zero_division=0))
        cms["keyword_rules"].append(confusion_matrix(y_test, kw_preds, labels=labels))

        # Sklearn models
        models = build_models(seed)
        for name, pipe in models.items():
            pipe.fit(X_train, y_train)
            preds = pipe.predict(X_test)
            metrics[name]["acc"].append(accuracy_score(y_test, preds))
            metrics[name]["macro_f1"].append(f1_score(y_test, preds, average="macro", zero_division=0))
            metrics[name]["per_class_recall"].append(recall_score(y_test, preds, labels=labels, average=None, zero_division=0))
            cms[name].append(confusion_matrix(y_test, preds, labels=labels))

    summary = {}
    best_model = None
    best_f1 = -1.0
    for name in model_names:
        f1_mean = float(np.mean(metrics[name]["macro_f1"]))
        rec_arr = np.mean(metrics[name]["per_class_recall"], axis=0)
        summary[name] = {
            "accuracy_mean": round(float(np.mean(metrics[name]["acc"])), 4),
            "accuracy_std": round(float(np.std(metrics[name]["acc"])), 4),
            "macro_f1_mean": round(f1_mean, 4),
            "macro_f1_std": round(float(np.std(metrics[name]["macro_f1"])), 4),
            "per_class_recall": {lbl: round(float(r), 4) for lbl, r in zip(labels, rec_arr)},
        }
        if f1_mean > best_f1:
            best_f1 = f1_mean
            best_model = name

    best_cm = np.mean(cms[best_model], axis=0).round(1).tolist()
    return {
        "labels": labels,
        "seeds": SEEDS,
        "models": summary,
        "best_model": best_model,
        "best_model_confusion_matrix_mean": best_cm,
    }


def evaluate_genre_shift(df: pd.DataFrame) -> dict:
    train_df = df[df["genre"] != "news"]
    test_df = df[df["genre"] == "news"]
    X_train, y_train = train_df["message"].tolist(), train_df["label"].tolist()
    X_test, y_test = test_df["message"].tolist(), test_df["label"].tolist()
    labels = sorted(df["label"].unique().tolist())

    results = {}
    kw_preds = predict_keyword_rules(X_test)
    results["keyword_rules"] = {
        "accuracy": round(float(accuracy_score(y_test, kw_preds)), 4),
        "macro_f1": round(float(f1_score(y_test, kw_preds, average="macro", zero_division=0)), 4),
    }
    for name, pipe in build_models(42).items():
        pipe.fit(X_train, y_train)
        preds = pipe.predict(X_test)
        results[name] = {
            "accuracy": round(float(accuracy_score(y_test, preds)), 4),
            "macro_f1": round(float(f1_score(y_test, preds, average="macro", zero_division=0)), 4),
            "per_class_recall": {
                lbl: round(float(r), 4)
                for lbl, r in zip(labels, recall_score(y_test, preds, labels=labels, average=None, zero_division=0))
            },
        }
    return {
        "train_genres": sorted(train_df["genre"].unique().tolist()),
        "test_genre": "news",
        "train_size": len(train_df),
        "test_size": len(test_df),
        "models": results,
    }


def retrain_production_model(df: pd.DataFrame, best_name: str, eval_summary: dict) -> dict:
    """Retrain production classifier on real disaster dataset (+ real citizen reports if present)."""
    train_df = df.copy()
    real_path = os.path.join(DATA_DIR, "real_citizen_reports.csv")
    citizen_eval = None
    if os.path.exists(real_path):
        cdf = pd.read_csv(real_path)
        if {"message", "label"}.issubset(cdf.columns):
            train_df = pd.concat([train_df[["message", "label"]], cdf[["message", "label"]]], ignore_index=True)

    pipe = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), max_features=20000, sublinear_tf=True)),
        ("clf", CalibratedClassifierCV(LinearSVC(class_weight="balanced", random_state=42), cv=3)),
    ])
    pipe.fit(train_df["message"].tolist(), train_df["label"].tolist())

    os.makedirs(os.path.dirname(MODEL_OUT_PATH), exist_ok=True)
    joblib.dump({"pipeline": pipe, "version": "v2.0.0-real", "labels": sorted(train_df["label"].unique().tolist())}, MODEL_OUT_PATH)

    if os.path.exists(real_path):
        cdf = pd.read_csv(real_path)
        if {"message", "label"}.issubset(cdf.columns):
            preds = pipe.predict(cdf["message"].tolist())
            citizen_eval = {
                "n_samples": len(cdf),
                "accuracy": round(float(accuracy_score(cdf["label"], preds)), 4),
                "macro_f1": round(float(f1_score(cdf["label"], preds, average="macro", zero_division=0)), 4),
            }

    return {
        "model_path": MODEL_OUT_PATH,
        "version": "v2.0.0-real",
        "training_samples": len(train_df),
        "real_citizen_reports_eval": citizen_eval,
    }


def main():
    df = load_dataset()
    print(f"Loaded {len(df)} deduplicated messages. Class counts: {dict(Counter(df['label']))}")

    strat = evaluate_stratified(df)
    genre = evaluate_genre_shift(df)
    prod = retrain_production_model(df, strat["best_model"], strat)

    output = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset": {
            "source": BASE_URL,
            "total_samples": len(df),
            "class_distribution": dict(Counter(df["label"])),
            "genre_distribution": dict(Counter(df["genre"])),
        },
        "stratified_5seed": strat,
        "genre_shift": genre,
        "production_retrain": prod,
    }

    os.makedirs(os.path.dirname(RESULTS_PATH), exist_ok=True)
    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)
    print(f"Wrote {RESULTS_PATH}")


if __name__ == "__main__":
    main()
