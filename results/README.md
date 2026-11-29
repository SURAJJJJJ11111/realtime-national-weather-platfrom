# Experiment Results & Reproducibility Guide

Every metric reported in the paper is computed by a reproducible script in `experiments/` and written to `results/*.json`. No numbers are hard-coded or invented.

## How to Regenerate Each File

1. **Historical Climatology (`ai-engine/data/climatology.json`)**
   ```bash
   python experiments/fetch_climatology.py
   ```
   Fetches 2015–2024 daily mean/min/max temperatures from the Open-Meteo Archive API for 10 Indian cities and computes per-city, day-of-year mean, std, min, and max.

2. **Classifier Evaluation (`results/classifier_eval.json`)**
   ```bash
   python experiments/eval_classifier.py
   ```
   Downloads `disaster_messages.csv` and `disaster_categories.csv`, deduplicates and filters to single-label messages (`floods`, `storm`, `cold`, `earthquake`, `fire`) + 1,500 `no_hazard` messages (seed=42), evaluates 6 models across 5 stratified 80/20 seeds (`42..46`) and genre shift (`non-news -> news`), and retrains the production classifier (`ai-engine/trained_models/classifier_v1.joblib`).

3. **Semantic Deduplication Evaluation (`results/dedup_eval.json`)**
   ```bash
   docker cp experiments/eval_deduplicator.py nwip_backend:/tmp/eval_deduplicator.py
   docker exec nwip_backend python /tmp/eval_deduplicator.py
   docker cp nwip_backend:/results/dedup_eval.json results/dedup_eval.json
   ```
   Evaluates 7 methods (`exact_match`, `token_jaccard`, `tfidf_word_cosine`, `char_ngram_cosine`, `lsa`, `sbert_cosine`, `sbert_with_gates`) on 1,140 labelled pairs with unseen paraphrase groups in the test split, validation-only threshold tuning, PR curves, and `0.85` vs tuned threshold comparison.

4. **Credibility Verifier Evaluation (`results/verifier_eval.json`)** *(Requires Phase 4 real ESP32 + API data)*
   ```bash
   python experiments/eval_verifier.py
   ```
   Queries only `stations.is_simulated = false` readings paired with real `weather_api_readings` and `climatology.json`, injects 4–40 °C offsets (5 seeds, temporal split), and evaluates 6 methods at 5% FPR on validation.

5. **Real ESP32 Station Evaluation (`results/station_eval.json` & `results/figures/station_timeseries.png`)** *(Requires Phase 4 real ESP32 data)*
   ```bash
   python experiments/eval_station.py
   ```
   Computes uptime, missing %, message delay, and Bias/MAE/RMSE vs Open-Meteo/API readings for `is_simulated = false` stations only.

6. **Pipeline Latency & Load Test (`results/pipeline_eval.json`)**
   ```bash
   python experiments/eval_pipeline.py --duration 300 --rates 10 50 100 200
   ```
   Runs 5-minute Kafka load tests at 10, 50, 100, and 200 msgs/s, recording throughput, loss %, p50/p95/p99 latency, CPU/memory, and machine specs.
