"""
Experiment 2: Semantic Deduplication Evaluation
Outputs: results/dedup_eval.json

Builds a >= 1,000-pair labelled dataset:
  - Positives: same weather event described differently (distinct paraphrase groups,
               split so test pairs use paraphrases unseen during validation tuning).
  - Negatives: (1) same event type in another city, (2) other event type in same city,
               (3) unrelated messages.

Compares 7 methods:
  1. exact_match
  2. token_jaccard
  3. tfidf_word_cosine
  4. char_ngram_cosine
  5. lsa (TF-IDF + TruncatedSVD 100-dim cosine)
  6. sbert_cosine (all-MiniLM-L6-v2)
  7. sbert_with_gates (SBERT + geo<=50km + time<=24h + same category)

Tunes thresholds on validation split only; reports precision, recall, F1, ROC-AUC
on unseen test pairs, PR-curve data, and 0.85 vs tuned threshold comparison.
"""
import json
import math
import os
import random
from datetime import datetime, timedelta, timezone

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import (
    auc,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sentence_transformers import SentenceTransformer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS_PATH = os.path.join(ROOT, "results", "dedup_eval.json")

CITIES = {
    "Delhi": (28.6139, 77.2090),
    "Mumbai": (19.0760, 72.8777),
    "Chennai": (13.0827, 80.2707),
    "Kolkata": (22.5726, 88.3639),
    "Bengaluru": (12.9716, 77.5946),
    "Hyderabad": (17.3850, 78.4867),
    "Pune": (18.5204, 73.8567),
    "Jaipur": (26.9124, 75.7873),
}

# Paraphrase groups: each group is a list of semantically equivalent descriptions
# Split by group_id into val vs test so test paraphrases are unseen during tuning.
PARAPHRASE_GROUPS = [
    ("Rainfall", [
        "Heavy downpour flooding main arterial roads in {city} with waterlogging.",
        "Torrential rain in {city} has submerged streets and slowed traffic.",
        "Severe rainfall reported across {city}; water accumulating on major roads.",
        "Continuous heavy showers causing street flooding in parts of {city}.",
    ]),
    ("Rainfall", [
        "Moderate to heavy rain began in {city} this morning with poor visibility.",
        "Steady rainfall hitting {city} since early morning, roads are slippery.",
        "Widespread rain showers across {city} reducing commuter visibility.",
        "Rain has been pouring steadily in {city} for the last two hours.",
    ]),
    ("Thunderstorm", [
        "Violent thunderstorm with frequent lightning and gusty winds in {city}.",
        "Severe lightning storm and strong thunderclaps shaking {city} right now.",
        "Intense thunderstorm cell moving over {city} bringing thunder and gusts.",
        "Dark storm clouds with continuous lightning strikes reported in {city}.",
    ]),
    ("Thunderstorm", [
        "Sudden squall and hailstorm damaging trees in {city}.",
        "Hail and thunderstorm winds uprooted branches across {city}.",
        "Thunderstorm accompanied by hailstones reported in {city} neighborhoods.",
        "Strong convective storm with hail hitting {city} this evening.",
    ]),
    ("Flood", [
        "River water overflowing banks and entering low-lying homes in {city}.",
        "Flash flood inundating residential colonies near the river in {city}.",
        "Rising floodwaters forcing evacuations in low-lying wards of {city}.",
        "Severe flooding in {city} as drainage and riverbanks overflow.",
    ]),
    ("Flood", [
        "Knee-deep floodwater inside ground floor shops in {city}.",
        "Urban flooding has entered commercial basements and shops in {city}.",
        "Streets turned into rivers with waist-deep water in {city} market.",
        "Waterlogging reached knee height across {city} central market.",
    ]),
    ("Heatwave", [
        "Scorching heatwave in {city} with temperatures crossing 45 degrees Celsius.",
        "Extreme heat in {city} today; mercury soared past 45C by noon.",
        "Blistering hot winds and 45C heatwave gripping {city}.",
        "Severe heatwave conditions in {city} as afternoon temperature hits 45C.",
    ]),
    ("Heatwave", [
        "Hot loo winds blowing across {city} making afternoons unbearable.",
        "Relentless dry heat and hot gusts affecting {city} residents.",
        "Intense afternoon heat stress and dry hot winds in {city}.",
        "Sweltering daytime heatwave continues for third day in {city}.",
    ]),
    ("Fog", [
        "Dense winter fog in {city} reducing highway visibility below 50 meters.",
        "Thick morning fog blankets {city}; drivers can barely see 50m ahead.",
        "Zero-visibility dense fog disrupting morning traffic in {city}.",
        "Heavy mist and fog enveloping {city} roads early today.",
    ]),
    ("DustStorm", [
        "Massive dust storm turning the sky orange and cutting visibility in {city}.",
        "Blinding sand and dust storm sweeping across {city} this afternoon.",
        "Thick wall of dust and strong winds hit {city}, sky turned dark.",
        "Severe dust storm engulfing {city} with choking airborne dust.",
    ]),
    ("StrongWind", [
        "Gale-force winds uprooting billboards and power lines in {city}.",
        "Fierce wind gusts knocked down electricity poles across {city}.",
        "High-velocity winds blowing off tin roofs and trees in {city}.",
        "Damaging strong winds sweeping through {city} causing power outages.",
    ]),
    ("StrongWind", [
        "Sudden high-speed wind gusts shaking windows in {city}.",
        "Strong gusty winds battering {city} ahead of approaching weather front.",
        "Powerful wind squall hitting {city} with 70 km/h gusts.",
        "Blustery gale winds sweeping across {city} this afternoon.",
    ]),
]

UNRELATED_TEXTS = [
    "Scheduled municipal water supply maintenance in sector 4 tomorrow morning.",
    "Local cricket tournament postponed to next Sunday due to ground repairs.",
    "New metro feeder bus route launched connecting railway station to tech park.",
    "Traffic police announced diversion near the central flyover for resurfacing.",
    "Electricity board scheduled transformer upgrade between 10 AM and 1 PM.",
    "School annual science exhibition inaugurated at the town hall today.",
]


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return r * 2 * math.asin(math.sqrt(a))


def build_pairs(seed: int = 42) -> tuple[list[dict], list[dict]]:
    """Build >= 1,000 labelled pairs split by paraphrase group into val and test."""
    rng = random.Random(seed)
    city_names = list(CITIES.keys())
    base_time = datetime(2025, 6, 15, 12, 0, tzinfo=timezone.utc)

    # Split paraphrase groups: 5 groups -> val, 7 groups -> test (unseen paraphrases in test)
    val_groups = list(range(0, 5))
    test_groups = list(range(5, len(PARAPHRASE_GROUPS)))

    def make_split_pairs(group_indices: list[int], target_pos: int, target_neg: int) -> list[dict]:
        pairs = []
        # Positives: different paraphrases from the SAME group & SAME city & <= 24h
        while len(pairs) < target_pos:
            g_idx = rng.choice(group_indices)
            cat, templates = PARAPHRASE_GROUPS[g_idx]
            t1, t2 = rng.sample(templates, 2)
            city = rng.choice(city_names)
            lat, lon = CITIES[city]
            lat_b = lat + rng.uniform(-0.08, 0.08)
            lon_b = lon + rng.uniform(-0.08, 0.08)
            ta = base_time + timedelta(hours=rng.uniform(0, 48))
            tb = ta + timedelta(hours=rng.uniform(-6, 6))
            pairs.append({
                "text_a": t1.format(city=city),
                "text_b": t2.format(city=city),
                "lat_a": lat, "lon_a": lon,
                "lat_b": lat_b, "lon_b": lon_b,
                "time_a": ta, "time_b": tb,
                "cat_a": cat, "cat_b": cat,
                "label": 1,
                "neg_type": None,
            })

        # Negatives: 3 balanced subtypes
        neg_count = 0
        while neg_count < target_neg:
            subtype = neg_count % 3
            if subtype == 0:
                # Same event type in ANOTHER city (> 50 km)
                g_idx = rng.choice(group_indices)
                cat, templates = PARAPHRASE_GROUPS[g_idx]
                t1, t2 = rng.sample(templates, 2)
                c1, c2 = rng.sample(city_names, 2)
                la, loa = CITIES[c1]
                lb, lob = CITIES[c2]
                ta = base_time + timedelta(hours=rng.uniform(0, 24))
                tb = ta + timedelta(hours=rng.uniform(-3, 3))
                pairs.append({
                    "text_a": t1.format(city=c1),
                    "text_b": t2.format(city=c2),
                    "lat_a": la, "lon_a": loa,
                    "lat_b": lb, "lon_b": lob,
                    "time_a": ta, "time_b": tb,
                    "cat_a": cat, "cat_b": cat,
                    "label": 0,
                    "neg_type": "same_event_other_city",
                })
            elif subtype == 1:
                # Other event type in the SAME city
                g1, g2 = rng.sample(group_indices, 2)
                cat1, tpl1 = PARAPHRASE_GROUPS[g1]
                cat2, tpl2 = PARAPHRASE_GROUPS[g2]
                if cat1 == cat2:
                    continue
                city = rng.choice(city_names)
                la, loa = CITIES[city]
                ta = base_time + timedelta(hours=rng.uniform(0, 24))
                tb = ta + timedelta(hours=rng.uniform(-3, 3))
                pairs.append({
                    "text_a": rng.choice(tpl1).format(city=city),
                    "text_b": rng.choice(tpl2).format(city=city),
                    "lat_a": la, "lon_a": loa,
                    "lat_b": la + 0.01, "lon_b": loa + 0.01,
                    "time_a": ta, "time_b": tb,
                    "cat_a": cat1, "cat_b": cat2,
                    "label": 0,
                    "neg_type": "other_event_same_city",
                })
            else:
                # Unrelated
                g_idx = rng.choice(group_indices)
                cat, templates = PARAPHRASE_GROUPS[g_idx]
                city = rng.choice(city_names)
                la, loa = CITIES[city]
                ta = base_time + timedelta(hours=rng.uniform(0, 24))
                pairs.append({
                    "text_a": rng.choice(templates).format(city=city),
                    "text_b": rng.choice(UNRELATED_TEXTS),
                    "lat_a": la, "lon_a": loa,
                    "lat_b": la, "lon_b": loa,
                    "time_a": ta, "time_b": ta + timedelta(hours=2),
                    "cat_a": cat, "cat_b": "Other",
                    "label": 0,
                    "neg_type": "unrelated",
                })
            neg_count += 1

        rng.shuffle(pairs)
        return pairs

    val_pairs = make_split_pairs(val_groups, target_pos=220, target_neg=220)    # 440 val
    test_pairs = make_split_pairs(test_groups, target_pos=350, target_neg=350)  # 700 test -> 1,140 total
    return val_pairs, test_pairs


def compute_scores(pairs: list[dict], sbert_model: SentenceTransformer) -> dict[str, np.ndarray]:
    texts_a = [p["text_a"] for p in pairs]
    texts_b = [p["text_b"] for p in pairs]
    all_texts = list(set(texts_a + texts_b))

    # 1. Exact match
    exact = np.array([1.0 if a.strip().lower() == b.strip().lower() else 0.0 for a, b in zip(texts_a, texts_b)])

    # 2. Token Jaccard
    jacc = []
    for a, b in zip(texts_a, texts_b):
        sa = set(a.lower().split())
        sb = set(b.lower().split())
        jacc.append(len(sa & sb) / max(len(sa | sb), 1))
    jacc = np.array(jacc)

    # 3. TF-IDF word cosine
    vec_w = TfidfVectorizer(ngram_range=(1, 2)).fit(all_texts)
    wa = vec_w.transform(texts_a)
    wb = vec_w.transform(texts_b)
    tfidf_w = np.asarray(wa.multiply(wb).sum(axis=1)).ravel()

    # 4. Char n-gram cosine
    vec_c = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)).fit(all_texts)
    ca = vec_c.transform(texts_a)
    cb = vec_c.transform(texts_b)
    char_cos = np.asarray(ca.multiply(cb).sum(axis=1)).ravel()

    # 5. LSA (TF-IDF + TruncatedSVD)
    n_comp = min(100, len(all_texts) - 1, wa.shape[1] - 1)
    svd = TruncatedSVD(n_components=max(10, n_comp), random_state=42).fit(vec_w.transform(all_texts))
    la = svd.transform(wa)
    lb = svd.transform(wb)
    la_norm = la / (np.linalg.norm(la, axis=1, keepdims=True) + 1e-9)
    lb_norm = lb / (np.linalg.norm(lb, axis=1, keepdims=True) + 1e-9)
    lsa_cos = np.sum(la_norm * lb_norm, axis=1)

    # 6. SBERT cosine
    emb_map = {t: e for t, e in zip(all_texts, sbert_model.encode(all_texts, normalize_embeddings=True))}
    ea = np.vstack([emb_map[t] for t in texts_a])
    eb = np.vstack([emb_map[t] for t in texts_b])
    sbert_cos = np.sum(ea * eb, axis=1)

    # 7. SBERT + geo/time/category gates
    gate_ok = []
    for p in pairs:
        dist = haversine_km(p["lat_a"], p["lon_a"], p["lat_b"], p["lon_b"])
        dt_h = abs((p["time_a"] - p["time_b"]).total_seconds()) / 3600.0
        cat_ok = (p["cat_a"] == p["cat_b"])
        gate_ok.append(1.0 if (dist <= 50.0 and dt_h <= 24.0 and cat_ok) else 0.0)
    sbert_gated = sbert_cos * np.array(gate_ok)

    return {
        "exact_match": exact,
        "token_jaccard": jacc,
        "tfidf_word_cosine": tfidf_w,
        "char_ngram_cosine": char_cos,
        "lsa": lsa_cos,
        "sbert_cosine": sbert_cos,
        "sbert_with_gates": sbert_gated,
    }


def tune_threshold(y_true: np.ndarray, scores: np.ndarray) -> float:
    best_t, best_f1 = 0.5, -1.0
    for t in np.linspace(0.05, 0.95, 91):
        preds = (scores >= t).astype(int)
        f1 = f1_score(y_true, preds, zero_division=0)
        if f1 > best_f1:
            best_f1 = f1
            best_t = float(t)
    return round(best_t, 4)


def eval_at_threshold(y_true: np.ndarray, scores: np.ndarray, thresh: float) -> dict:
    preds = (scores >= thresh).astype(int)
    p, r, t_arr = precision_recall_curve(y_true, scores)
    step = max(1, len(p) // 25)
    return {
        "threshold": round(float(thresh), 4),
        "precision": round(float(precision_score(y_true, preds, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, preds, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, preds, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_true, scores)), 4),
        "pr_auc": round(float(auc(r, p)), 4),
        "pr_curve": {
            "precision": [round(float(x), 4) for x in p[::step]],
            "recall": [round(float(x), 4) for x in r[::step]],
        },
    }


def main():
    val_pairs, test_pairs = build_pairs(seed=42)
    print(f"Built {len(val_pairs)} val pairs and {len(test_pairs)} test pairs (total={len(val_pairs)+len(test_pairs)}).")

    sbert = SentenceTransformer("all-MiniLM-L6-v2")
    val_scores = compute_scores(val_pairs, sbert)
    test_scores = compute_scores(test_pairs, sbert)

    y_val = np.array([p["label"] for p in val_pairs])
    y_test = np.array([p["label"] for p in test_pairs])

    methods = {}
    for name in val_scores:
        tuned_t = tune_threshold(y_val, val_scores[name])
        methods[name] = eval_at_threshold(y_test, test_scores[name], tuned_t)

    output = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset": {
            "total_pairs": len(val_pairs) + len(test_pairs),
            "val_pairs": len(val_pairs),
            "test_pairs": len(test_pairs),
            "unseen_paraphrase_test": True,
        },
        "methods": methods,
        "threshold_085_vs_tuned": {
            "sbert_cosine_at_085": eval_at_threshold(y_test, test_scores["sbert_cosine"], 0.85),
            "sbert_cosine_tuned": methods["sbert_cosine"],
            "sbert_with_gates_at_085": eval_at_threshold(y_test, test_scores["sbert_with_gates"], 0.85),
            "sbert_with_gates_tuned": methods["sbert_with_gates"],
        },
    }

    os.makedirs(os.path.dirname(RESULTS_PATH), exist_ok=True)
    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)
    print(f"Wrote {RESULTS_PATH}")


if __name__ == "__main__":
    main()
