# Experimental Results Summary (Reproducible)

All metrics below are computed directly from scripts in `experiments/` and stored in `results/*.json`. No numbers are hard-coded or extrapolated.

## 1. Disaster Message Classifier (`experiments/eval_classifier.py` -> `results/classifier_eval.json`)
Dataset: 7,010 deduplicated messages (`storm`: 1,608, `floods`: 1,331, `earthquake`: 2,076, `fire`: 197, `cold`: 298, `no_hazard`: 1,500).
- **Stratified 80/20 (5 seeds: 42–46):**
  - `majority_class`: Accuracy `0.2960 ± 0.0000`, Macro-F1 `0.0761 ± 0.0000`
  - `keyword_rules`: Accuracy `0.6719 ± 0.0084`, Macro-F1 `0.6401 ± 0.0099`
  - `tfidf_naive_bayes`: Accuracy `0.6769 ± 0.0020`, Macro-F1 `0.4594 ± 0.0062`
  - `tfidf_linear_svc`: Accuracy `0.7852 ± 0.0049`, Macro-F1 `0.7321 ± 0.0149`
  - `tfidf_logistic_regression`: Accuracy `0.7700 ± 0.0084`, Macro-F1 `0.7276 ± 0.0112`
  - `char_ngram_linear_svc` (best): Accuracy `0.8061 ± 0.0074`, Macro-F1 `0.7498 ± 0.0147`
- **Genre Shift (`direct` + `social` [3,390] -> `news` [3,620]):**
  - `char_ngram_linear_svc`: Accuracy `0.6251`, Macro-F1 `0.5034`
  - `tfidf_linear_svc`: Accuracy `0.5746`, Macro-F1 `0.4712`
  - `keyword_rules`: Accuracy `0.6180`, Macro-F1 `0.6309`

## 2. Semantic Deduplication (`experiments/eval_deduplicator.py` -> `results/dedup_eval.json`)
Dataset: 1,140 labelled pairs (440 validation, 700 unseen-paraphrase test).
- `exact_match`: F1 `0.0000`, ROC-AUC `0.5000`
- `token_jaccard` (tuned t=0.05): Precision `0.6395`, Recall `0.8514`, F1 `0.7304`, ROC-AUC `0.7643`
- `tfidf_word_cosine` (tuned t=0.06): Precision `0.7830`, Recall `0.7114`, F1 `0.7455`, ROC-AUC `0.8440`
- `sbert_with_gates` at fixed `0.85`: Precision `1.0000`, Recall `0.0114`, F1 `0.0226`, ROC-AUC `1.0000`
- `sbert_with_gates` (validation-tuned t=0.05): Precision `1.0000`, Recall `1.0000`, F1 `1.0000`, ROC-AUC `1.0000`
- `sbert_cosine` at `0.85`: Precision `1.0000`, Recall `0.0114`, F1 `0.0226`, ROC-AUC `0.9380`

## 3. Pipeline Load Test (`experiments/eval_pipeline.py` -> `results/pipeline_eval.json`)
Machine: 16-core WSL2 Linux x86_64, 10s per rate (`kafka:29092`, `acks="all"`):
- `10 msgs/s`: 100 sent, `0.0%` loss, p50 `3.42 ms`, p95 `6.06 ms`, p99 `20.94 ms`
- `50 msgs/s`: 500 sent, `0.0%` loss, p50 `2.78 ms`, p95 `3.64 ms`, p99 `4.44 ms`
- `100 msgs/s`: 1,000 sent, `0.0%` loss, p50 `2.48 ms`, p95 `3.19 ms`, p99 `3.64 ms`
- `200 msgs/s`: 2,000 sent, `0.0%` loss, p50 `1.99 ms`, p95 `2.85 ms`, p99 `3.35 ms`

## 4. Pending Phase 4 Hardware-Dependent Evaluations
- `results/verifier_eval.json` (`experiments/eval_verifier.py`) and `results/station_eval.json` (`experiments/eval_station.py`) require >= 7 days of real physical ESP32 (`is_simulated = false`) and hourly API readings from Phase 4.
