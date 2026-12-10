# NASA POWER Integration & Multi-Source Cross-Dataset Validation (NWIP / SIH26069)

## 1. Research Objective & Motivation

The National Weather Intelligence Platform (NWIP) verifies citizen weather reports and IoT telemetry against historical climatology and live meteorological APIs. Relying on a single historical gridded reanalysis product (Open-Meteo Archive / ERA5-IFS) introduces single-product spatial grid bias—particularly in topographically complex or coastal Indian cities (e.g., Ludhiana, Patna, Mumbai).

This study integrates **NASA POWER (Prediction Of Worldwide Energy Resources)** as a second independent historical gridded reference source alongside Open-Meteo and live OpenWeatherMap readings, and evaluates:
1. Cross-source agreement between NASA POWER and Open-Meteo across 15 Indian cities (2015–2024).
2. Cross-dataset generalization of five anomaly-detection models under strict chronological splits.
3. Whether multi-source historical climatology improves physical plausibility scoring in `ai-engine/verification/verifier.py`.

> **Important Epistemic Constraint:** Agreement between two gridded weather products (Open-Meteo and NASA POWER) is **not** treated as independent ground-truth confirmation of real-world weather. Instead, combining both products defines a conservative physical plausibility envelope that mitigates single-product grid bias.

---

## 2. Dataset Provenance & Standardization

### 2.1 Data Sources
- **NASA POWER Daily Point API**: `https://power.larc.nasa.gov/api/temporal/daily/point` (`community=RE`, no API key required).
  - Parameters: `T2M` (°C), `T2M_MAX` (°C), `T2M_MIN` (°C), `RH2M` (%), `PRECTOTCORR` (mm/day), `WS10M` (m/s), `PS` (kPa).
  - Unit standardization: `WS10M × 3.6 → km/h`; `PS × 10.0 → hPa`.
- **Open-Meteo Historical Archive API**: `https://archive-api.open-meteo.com/v1/archive` (`timezone=Asia/Kolkata`).
  - Parameters: `temperature_2m_mean` (°C), `temperature_2m_max` (°C), `temperature_2m_min` (°C), `relative_humidity_2m_mean` (%), `precipitation_sum` (mm), `wind_speed_10m_mean` (km/h), `surface_pressure_mean` (hPa).

### 2.2 Spatial & Temporal Coverage
- **15 Indian Cities** (matching `data-pipeline/producers/weather_api_producer.py`): Mumbai, Delhi, Bangalore, Hyderabad, Chennai, Kolkata, Ahmedabad, Pune, Jaipur, Ludhiana, Lucknow, Bhopal, Patna, Bhubaneswar, Guwahati.
- **Period**: `2015-01-01` to `2024-12-31` (3,653 days × 15 cities = **54,795** daily city-wise records per source).
- **Data Quality (`results/nasa_dataset_summary.json`)**:
  - Raw records: `54,795` (NASA POWER), `54,795` (Open-Meteo)
  - Duplicates removed: `0` (both)
  - Missing values & range violations: `0` (both)
  - Cleaned records: `54,795` (both)

### 2.3 Cross-Source Agreement (54,795 Paired Daily Records)

| Variable | NASA POWER Mean ± SD | Open-Meteo Mean ± SD | Pearson *r* | MAE | RMSE | Bias (NASA − OM) |
|---|---:|---:|---:|---:|---:|---:|
| `temp_mean_c` (°C) | 25.66 ± 5.64 | 25.39 ± 4.98 | 0.9636 | 1.2368 | 1.5999 | +0.2661 |
| `temp_max_c` (°C) | 31.98 ± 5.59 | 30.64 ± 4.97 | 0.9231 | 2.0143 | 2.5386 | +1.3359 |
| `temp_min_c` (°C) | 20.37 ± 6.16 | 20.94 ± 5.54 | 0.9642 | 1.3489 | 1.7723 | −0.5678 |
| `humidity_pct` (%) | 61.90 ± 21.77 | 67.71 ± 17.93 | 0.8428 | 9.6090 | 13.0906 | −5.8149 |
| `precipitation_mm` (mm/day) | 3.66 ± 9.85 | 3.59 ± 10.02 | 0.6812 | 2.7764 | 7.9370 | +0.0740 |
| `wind_speed_kmh` (km/h) | 11.50 ± 4.99 | 9.91 ± 4.22 | 0.8608 | 2.3132 | 2.9969 | +1.5923 |
| `surface_pressure_hpa` (hPa) | 977.43 ± 27.25 | 981.13 ± 28.69 | 0.9327 | 5.2888 | 11.0034 | −3.7059 |

---

## 3. Experimental Setup & Anti-Leakage Protocol

### 3.1 Chronological Splits (`experiments/eval_nasa_cross_dataset.py`)
- **Train**: `2015-01-01` to `2020-12-31` (6 years)
- **Validation**: `2021-01-01` to `2022-12-31` (2 years) — used strictly for 5% FPR threshold calibration on genuine samples.
- **Test**: `2023-01-01` to `2024-12-31` (2 years) — strictly held-out future period.
- **Zero Leakage**: Per-city, day-of-year climatology (`mean`, `std`, `min`, `max`) is computed **strictly from the 2015–2020 training split**.

### 3.2 Anomaly Labeling Disclosure
Anomaly labels in `nasa_cross_dataset_eval.json` and `nasa_ablation_eval.json` are **synthetically generated** by perturbing 50% of daily mean temperature records with uniform random offsets in `[4.0, 40.0] °C` across three severity bands (`subtle`: 4–8 °C, `moderate`: 8–15 °C, `gross`: 15–40 °C) over 5 random seeds (`42–46`). These synthetic perturbations benchmark physical-plausibility anomaly detection and are **not** real citizen misinformation.

### 3.3 Models Compared
1. **Historical Climatology Baseline** (`|T_reported − clim_mean|`)
2. **Z-Score Anomaly Detection** (`|T_reported − clim_mean| / max(clim_std, 1.0)`)
3. **Daily Temperature Range Baseline** (`max(0, clim_min − 5 − T_reported, T_reported − (clim_max + 5))`)
4. **Logistic Regression** (features: `clim_dev`, `clim_z`, `daily_range_dev`, `diurnal_range`, `humidity_pct`)
5. **Gradient Boosting Classifier** (100 trees, max depth 3, same 5 features)

---

## 4. Measured Results

### 4.1 Cross-Dataset Generalization (`results/nasa_cross_dataset_eval.json`, 5-Seed Mean ± SD on 2023–2024 Test)

| Regime (Train → Test) | Model | Accuracy | Macro-F1 | ROC-AUC | PR-AUC | FPR |
|---|---|---:|---:|---:|---:|---:|
| **OM → OM** | Historical Climatology | 0.9672 ± 0.0012 | 0.9672 ± 0.0012 | 0.9962 ± 0.0004 | 0.9968 | 0.0510 |
| **OM → OM** | Logistic Regression | 0.9657 ± 0.0006 | 0.9657 ± 0.0006 | 0.9958 ± 0.0005 | 0.9965 | 0.0523 |
| **OM → OM** | Gradient Boosting | 0.9649 ± 0.0016 | 0.9649 ± 0.0016 | 0.9869 ± 0.0042 | 0.9770 | 0.0541 |
| **NASA → NASA** | Historical Climatology | 0.9675 ± 0.0016 | 0.9675 ± 0.0016 | 0.9956 ± 0.0005 | 0.9963 | 0.0456 |
| **NASA → NASA** | Logistic Regression | 0.9645 ± 0.0014 | 0.9645 ± 0.0014 | 0.9949 ± 0.0006 | 0.9958 | 0.0504 |
| **NASA → NASA** | Gradient Boosting | 0.9653 ± 0.0018 | 0.9653 ± 0.0018 | 0.9903 ± 0.0008 | 0.9855 | 0.0485 |
| **OM → NASA** (Shift) | Logistic Regression | 0.9363 ± 0.0012 | 0.9362 ± 0.0012 | 0.9915 ± 0.0009 | 0.9932 | 0.1080 |
| **OM → NASA** (Shift) | Gradient Boosting | 0.9333 ± 0.0024 | 0.9332 ± 0.0024 | 0.9568 ± 0.0063 | 0.9147 | 0.1135 |
| **NASA → OM** (Shift) | Logistic Regression | 0.9473 ± 0.0008 | 0.9473 ± 0.0008 | 0.9912 ± 0.0007 | 0.9929 | 0.0819 |
| **NASA → OM** (Shift) | Gradient Boosting | 0.9468 ± 0.0026 | 0.9468 ± 0.0026 | 0.9831 ± 0.0028 | 0.9747 | 0.0832 |
| **Combined → OM** | Logistic Regression | 0.9663 ± 0.0014 | 0.9663 ± 0.0014 | 0.9951 ± 0.0005 | 0.9960 | 0.0473 |
| **Combined → OM** | Gradient Boosting | 0.9657 ± 0.0012 | 0.9657 ± 0.0012 | 0.9927 ± 0.0008 | 0.9900 | 0.0483 |
| **Combined → NASA** | Logistic Regression | 0.9628 ± 0.0010 | 0.9628 ± 0.0010 | 0.9948 ± 0.0007 | 0.9959 | 0.0549 |
| **Combined → NASA** | Gradient Boosting | 0.9628 ± 0.0013 | 0.9628 ± 0.0013 | 0.9928 ± 0.0008 | 0.9891 | 0.0542 |

**Key Finding**: Under cross-dataset shift (`OM → NASA` and `NASA → OM`), single-source models suffer a **2× increase in FPR** (`0.054 → 0.114`) and a ~3.1% Macro-F1 drop due to inter-product biases. Training on the **combined multi-source dataset** restores FPR to `0.048–0.055` and Macro-F1 to `0.963–0.966` across both domains simultaneously.

### 4.2 Credibility Verifier Ablation Study (`results/nasa_ablation_eval.json`)

Evaluated `ai-engine/verification/verifier.py` (`compute_credibility`) on 2,000 validation and 2,000 held-out test records per seed (5 seeds):

| Verifier Configuration | Accuracy | Precision | Recall | Macro-F1 | ROC-AUC | FPR |
|---|---:|---:|---:|---:|---:|---:|
| **Open-Meteo Only** (Baseline) | 0.9688 ± 0.0025 | 0.9668 ± 0.0044 | 0.9710 ± 0.0025 | 0.9688 ± 0.0025 | 0.9836 ± 0.0012 | 0.0334 |
| **NASA POWER Only** | 0.9497 ± 0.0055 | 0.9407 ± 0.0096 | 0.9600 ± 0.0021 | 0.9497 ± 0.0055 | 0.9755 ± 0.0012 | 0.0606 |
| **Multi-Source (OM + NASA POWER)** | 0.9678 ± 0.0024 | **0.9770 ± 0.0049** | 0.9582 ± 0.0029 | 0.9678 ± 0.0024 | 0.9774 ± 0.0013 | **0.0226** |

**Key Finding**: Incorporating NASA POWER into the verifier's climatology envelope reduces the False Positive Rate on genuine observations by **32.3% relative** (`0.0334 → 0.0226`) and increases Precision from `0.9668` to `0.9770`, while maintaining `1.0000` recall on gross anomalies.

---

## 5. Architecture & UI Integration

- **AI Engine**: `ai-engine/verification/climatology.py` and `ai-engine/verification/verifier.py` optionally accept `nasa_climatology_mean`, `nasa_climatology_std`, `nasa_daily_temp_min`, and `nasa_daily_temp_max`. When both Open-Meteo and NASA POWER climatologies are present, `_physical_plausibility` computes an ensemble mean, pooled standard deviation incorporating inter-product spread, and union min/max bounds.
- **Streaming Pipeline**: `data-pipeline/consumers/main_consumer.py` populates both Open-Meteo and NASA POWER climatology context for incoming citizen reports.
- **Backend API**:
  - `GET /api/v1/weather/historical-comparison` serves pre-aggregated 2015–2024 monthly and annual comparisons (`ai-engine/data/historical_comparison.json`), source provenance, availability, and cross-source agreement metrics.
  - `POST /api/v1/ai/verify` accepts optional `city` and `use_nasa_power` fields.
- **Frontend UI**: `frontend/components/charts/HistoricalComparisonPanel.tsx` (embedded in `/station` and `/analytics`) displays interactive Temperature, Humidity, and Precipitation comparison charts with an explicit **Historical Reference (2015–2024) · Not Live Telemetry** badge.

---

## 6. Generated Figures (`results/figures/nasa_power/`)
1. `fig1_dataset_comparison.png` — City-wise Temperature MAE and Pearson correlation (NASA POWER vs Open-Meteo).
2. `fig2_model_performance.png` — Macro-F1 and ROC-AUC across all 5 models on Open-Meteo and NASA POWER.
3. `fig3_roc_pr_curves.png` — ROC and Precision-Recall curves for all 5 models.
4. `fig4_confusion_matrices.png` — Confusion matrices for Historical Climatology vs Gradient Boosting on NASA POWER.
5. `fig5_cross_dataset_generalization.png` — Cross-dataset generalization across all 6 train→test regimes.
6. `fig6_ablation_study.png` — Credibility Verifier ablation (Open-Meteo only vs NASA POWER only vs Multi-Source).
7. `fig7_historical_weather_comparison.png` — 2015–2024 monthly mean temperature comparison for Delhi, Mumbai, Chennai, and Guwahati.

---

## 7. Limitations & Pending Work
1. **Synthetic Anomaly Evaluation**: Benchmark evaluations use synthetic temperature perturbations (`[4, 40] °C`), not real annotated citizen misinformation.
2. **Gridded Product Resolution**: Both NASA POWER (~0.5° × 0.625° MERRA-2) and Open-Meteo (~0.1°–0.25° ERA5/IFS) are gridded products; microclimate urban heat islands and localized convective rainfall can differ from point observations.
3. **Physical Sensor Validation**: Hardware ESP32 field logging (`is_simulated = false`) is still required before claiming physical sensor validation (`results/verifier_eval.json` and `results/station_eval.json`).
