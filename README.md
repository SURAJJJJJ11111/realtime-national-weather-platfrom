# National Weather Intelligence Platform (NWIP)
### SIH26069 | Capstone Project

A centralized, real-time, AI-powered weather intelligence, crowdsourced hazard verification, and historical climatology validation platform for India. It ingests weather observations from live APIs, physical IoT hardware, simulated sensor nodes, and citizen reports; verifies and deduplicates events using machine learning and multi-source climatology; and visualizes live conditions, advisories, and 24h–72h hazard forecasts on an interactive India synoptic map.

---

## Key Features & Data Channels

### 1. Four Real-Time Data Ingestion Channels
- **Live OpenWeatherMap Poller (`backend/app/services/live_weather_poller.py`):** Polls India's 749-district catalog in rotating batches via APScheduler (and on-demand via `POST /api/v1/weather/refresh-live`) with free-tier quota guards (`<= 45 calls/min`, `<= 25,000 calls/24h`).
- **Physical Hardware Station (`scripts/arduino_serial_bridge.py`):** Auto-detects an Arduino over USB Serial (e.g., `COM5` @ `9600` baud), registers it as `ARDUINO_01` (`is_simulated = false`), and streams live temperature (°C) and humidity (%) readings to PostgreSQL every 5 seconds.
- **Simulated IoT Test Nodes:** Five simulated stations (`DL001`, `MH001`, `PB001`, `RJ001`, `TN001`, marked `is_simulated = true` / `[S]`) generating synthetic traces for testing, strictly separated from real hardware records.
- **Citizen Weather Reports (`/report` -> `POST /api/v1/reports`):** Public hazard reporting with EXIF/GPS-stripped photo uploads, routed through Apache Kafka (`weather.citizen`) -> AI classification -> semantic deduplication -> multi-source credibility verification -> PostgreSQL -> WebSocket live broadcast.

### 2. Historical Climatology (NASA POWER + Open-Meteo, 2015–2024)
- Automated collector (`experiments/fetch_nasa_power.py`) standardizes 10 years of daily records across 15 Indian cities (**54,795 paired daily records** per source, 0 missing values).
- Pre-aggregated climatology (`ai-engine/data/nasa_power_climatology.json` and `ai-engine/data/historical_comparison.json`) powers fast API lookups (`GET /api/v1/weather/historical-comparison`) and physical plausibility verification.

### 3. AI / ML Engine (`ai-engine/`)
- **Event Classifier (`classification/classifier.py`):** 7-category weather event classification (`Rainfall`, `Thunderstorm`, `Flood`, `Heatwave`, `Fog`, `DustStorm`, `StrongWind`).
- **Semantic Deduplicator (`deduplication/deduplicator.py`):** `all-MiniLM-L6-v2` Sentence Transformers + Haversine geographic gate + time-window gate + `pgvector` cosine similarity.
- **Multi-Source Credibility Verifier (`verification/verifier.py`, `verification/climatology.py`):** Weighted fusion of text plausibility (`0.30`), source reliability (`0.20`), location consistency (`0.25`), and physical plausibility (`0.25`) against India limits, live OpenWeatherMap/station deltas, and a combined Open-Meteo + NASA POWER climatology envelope.
- **ML Weather Hazard Risk Predictor (`risk_prediction/predictor.py`):** `GradientBoostingClassifier` (`risk-gb-v1`) predicting `low` / `moderate` / `high` risk across all live OpenWeatherMap districts and IoT/hardware stations (`POST /api/v1/ai/predict-risk`, `GET /api/v1/ai/live-risk-overview`).
- **Calibrated 24h / 48h / 72h Hazard Forecaster (`risk_prediction/forecaster.py`):** `GradientBoostingClassifier` + `CalibratedClassifierCV` (`hazard-cal-v1`) predicting calibrated probabilities for `heavy_rainfall`, `extreme_heat`, `extreme_cold`, and `strong_winds`.
- **Platform Advisory Engine (`backend/app/services/advisory_engine.py`):** Deterministic meteorological threshold rules on live OpenWeatherMap readings generating threshold-validated alerts with explicit `issued_by` and `data_source` provenance.

---

## Tech Stack

| Layer | Technologies |
|-------|-------------|
| **Frontend** | Next.js 14 (App Router), TypeScript, Tailwind CSS, Leaflet (36-unit India GeoJSON synoptic map), Recharts, Tufte-style SVG small multiples, WebSocket live alerts, Light/Dark theme, English/Hindi toggle |
| **Backend** | FastAPI (Python 3.12), SQLAlchemy 2.0, Alembic, Pydantic v2, APScheduler, JWT `httpOnly` cookies + CSRF protection, bcrypt, SlowAPI |
| **Streaming & Messaging** | Apache Kafka + Zookeeper, Eclipse Mosquitto MQTT broker (TLS 8883 + bridge), Redis pub/sub |
| **Databases** | PostgreSQL 16 + PostGIS + TimescaleDB + `pgvector` |
| **Containerization** | 10-service Docker Compose stack (`postgres`, `zookeeper`, `kafka`, `kafka-ui`, `mosquitto`, `redis`, `backend`, `frontend`, `consumer`, `mqtt-bridge`) |

---

## Quick Start

### Prerequisites
- Docker Desktop 4.x+
- Python 3.12+ (optional, for local experiments / Arduino serial bridge)
- Node.js 18+ (optional, for local frontend development)

### 1. Clone and Configure
```bash
git clone https://github.com/SURAJJJJJ11111/realtime-national-weather-platfrom.git
cd national-weather-platform
cp .env.example .env
# Edit .env and add your OPENWEATHER_API_KEY
```

### 2. Start All Services
```bash
docker compose up -d
```
*(If Kafka fails on the very first startup after a reboot, run `docker compose up -d` once more.)*

Verify all 10 containers are running:
```bash
docker compose ps
```

### 3. Seed Stations & Create Kafka Topics (First-Time Only)
Database tables are migrated automatically on backend startup. To seed initial stations, demo users, and Kafka topics:
```powershell
docker cp scripts/seed.py nwip_backend:/tmp/seed.py
docker exec -e PYTHONPATH=/app nwip_backend python /tmp/seed.py
docker exec nwip_backend rm -f /tmp/seed.py
.\scripts\create_topics.ps1
```

**Demo Logins (after seeding):**
- **Admin:** `admin@nwip.dev` / `Admin@12345`
- **Moderator:** `mod@nwip.dev` / `Mod@12345`

### 4. Access the Platform

| Page / Service | URL |
|----------------|-----|
| Overview & Synoptic Map | http://localhost:3000 |
| Full-Screen India Map | http://localhost:3000/map |
| Weather Events | http://localhost:3000/events |
| Weather Alerts & Advisories | http://localhost:3000/alerts |
| Stations & NASA POWER Comparison | http://localhost:3000/station |
| ML Predictions & 72h Forecasting | http://localhost:3000/predictions |
| Citizen Report Form | http://localhost:3000/report |
| Moderator / Admin Console | http://localhost:3000/admin |
| Backend API Docs (Swagger) | http://localhost:8000/api/v1/docs |
| Health Check | http://localhost:8000/api/v1/health |
| Kafka UI | http://localhost:8080 |

---

## Optional Workflows

### Stream Live Arduino Hardware Data (USB Serial)
```bash
python scripts/arduino_serial_bridge.py
# Or specify port explicitly:
python scripts/arduino_serial_bridge.py --port COM5 --baud 9600
```

### Re-run NASA POWER Experiments & ML Training
```bash
python experiments/fetch_nasa_power.py
python experiments/eval_nasa_cross_dataset.py
docker exec nwip_backend python /ai-engine/risk_prediction/train.py
docker exec nwip_backend python /ai-engine/risk_prediction/train_forecaster.py
```

### Run Verification Tests
```bash
docker exec nwip_backend python -m pytest tests/test_ai.py tests/test_health.py tests/test_nasa_power.py -v
```

### Stop the Stack
```bash
# Recommended (preserves database volume, stations, and weather data):
docker compose down

# Full reset (deletes postgres_data volume; requires re-running seed.py):
docker compose down -v
```

---

## Project Structure

```
national-weather-platform/
├── frontend/          # Next.js 14 (App Router), TypeScript, Tailwind CSS, Leaflet, Recharts
├── backend/           # FastAPI, SQLAlchemy 2.0, APScheduler, advisory & forecast services
├── ai-engine/         # Classifier, SBERT deduplicator, verifier, risk predictor, 72h forecaster
├── data-pipeline/     # Kafka producers/consumers, MQTT bridge
├── experiments/       # NASA POWER & Open-Meteo data fetchers and cross-dataset evaluation
├── results/           # Measured evaluation JSONs and generated experiment figures
├── report_figures/    # UI screenshots and publication figures
├── infrastructure/    # Docker configs, DB init scripts
├── docs/              # Architecture, API, and NASA POWER integration documentation
├── scripts/           # Seeding, Kafka topic setup, Arduino USB serial bridge
└── docker-compose.yml # 10-service container orchestration
```

---

## Verified Evaluation Summary

| Module | Dataset / Protocol | Key Measured Result |
|--------|--------------------|---------------------|
| **Disaster Classifier** (`char_ngram_linear_svc`) | 7,010 deduplicated messages, 5 seeds | Accuracy `0.8061 ± 0.0074`, Macro-F1 `0.7498 ± 0.0147` |
| **Semantic Deduplicator** (`sbert_with_gates`) | 700 unseen-paraphrase test pairs | F1 `1.0000`, ROC-AUC `1.0000` |
| **Kafka Pipeline Load Test** | 10s per rate (`10` & `200 msgs/s`) | `0.0%` loss, p99 `3.35 ms` at `200 msgs/s` |
| **NASA POWER vs Open-Meteo Agreement** | 54,795 paired city-days (2015–2024) | Mean Temp `r = 0.9636`, MAE `1.2368 °C` |
| **Multi-Source Credibility Verifier** | Open-Meteo + NASA POWER ablation (5 seeds) | Accuracy `0.9678 ± 0.0024`, FPR `0.0226` (32.3% relative FPR reduction vs OM-only) |
| **ML Risk Predictor** (`risk-gb-v1`) | Chronological Test 2023–2024 (`n = 21,930`) | Accuracy `0.9595`, Macro-F1 `0.9152` |
| **72h Hazard Forecaster** (`hazard-cal-v1`) | Chronological Test 2023–2024 (`n = 10,950` / `10,920`) | 24h ROC-AUC: `0.9200` (rain), `0.9923` (heat), `0.9942` (cold), `0.9744` (wind) |

---

## External API Setup

### OpenWeatherMap (Required for Live District Data)
1. Register at https://openweathermap.org/api
2. Generate an API key
3. Set `OPENWEATHER_API_KEY=your_key` in `.env`

Without an API key, the platform falls back to clearly labeled simulated data. NASA POWER and Open-Meteo historical APIs require no API key.

## License
Academic / Capstone use only.
