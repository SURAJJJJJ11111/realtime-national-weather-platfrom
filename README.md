# National Weather Intelligence Platform (NWIP)

**One map. Four data streams. Every claim verified.**

NWIP is a real-time weather intelligence system for India. It pulls observations from live APIs, a physical Arduino sensor, simulated IoT stations, and ordinary citizens, then asks a hard question of every single reading: *can this actually be true?* Machine learning classifies the events, removes duplicates, and cross-checks each report against ten years of climatology before anything reaches the map.

The result is a live India synoptic map with verified events, rule-based advisories, and calibrated 24h / 48h / 72h hazard forecasts.

> SIH26069 | Capstone Project

---

## The Problem

Weather data in India is plentiful but scattered. Official feeds lag, citizen reports are noisy, sensors drift, and one flooded street can generate fifty near-identical posts. Raw volume does not help anyone make a decision. Trust does.

NWIP is built around that idea: collect from everywhere, believe nothing blindly, and show only what survives verification.

---

## How It Works

```mermaid
flowchart LR
    A[OpenWeatherMap<br/>749 districts] --> K
    B[Arduino Station<br/>USB Serial] --> K
    C[Simulated IoT Nodes<br/>5 stations] --> K
    D[Citizen Reports<br/>EXIF-stripped photos] --> K
    K[Apache Kafka] --> E[AI Classification]
    E --> F[Semantic Deduplication]
    F --> G[Multi-Source Verification]
    G --> H[(PostgreSQL + PostGIS<br/>TimescaleDB + pgvector)]
    H --> I[WebSocket Broadcast]
    I --> J[Live India Map]
```

---

## Four Ways Data Enters the System

### 1. Live OpenWeatherMap Poller
Covers India's full **749-district catalog** in rotating batches through APScheduler, with on-demand refresh via `POST /api/v1/weather/refresh-live`. Built-in quota guards keep it inside free-tier limits: at most 45 calls per minute and 25,000 per day.
`backend/app/services/live_weather_poller.py`

### 2. Physical Hardware Station
Plug in an Arduino and the bridge does the rest. It auto-detects the board over USB Serial (for example `COM5` at 9600 baud), registers it as `ARDUINO_01` with `is_simulated = false`, and streams temperature and humidity into PostgreSQL every 5 seconds.
`scripts/arduino_serial_bridge.py`

### 3. Simulated IoT Test Nodes
Five synthetic stations (`DL001`, `MH001`, `PB001`, `RJ001`, `TN001`) generate test traces so the pipeline can be exercised without hardware. They are flagged `is_simulated = true`, shown as `[S]` in the interface, and kept strictly apart from real hardware records.

### 4. Citizen Weather Reports
Anyone can report a hazard at `/report` (`POST /api/v1/reports`). Photos have their EXIF and GPS data stripped on upload. Each report then travels through:

Kafka (`weather.citizen`) -> AI classification -> semantic deduplication -> multi-source credibility check -> PostgreSQL -> live WebSocket broadcast.

---

## Ten Years of Memory

Every incoming claim is judged against history. The collector (`experiments/fetch_nasa_power.py`) standardizes **10 years of daily records (2015-2024) across 15 Indian cities** from both NASA POWER and Open-Meteo: **54,795 paired daily records per source, zero missing values.**

Pre-aggregated climatology (`ai-engine/data/nasa_power_climatology.json` and `ai-engine/data/historical_comparison.json`) keeps lookups fast through `GET /api/v1/weather/historical-comparison` and powers the physical plausibility checks.

---

## The Intelligence Layer

| Component | What it does | Under the hood |
|-----------|--------------|----------------|
| **Event Classifier** | Sorts reports into 7 categories: Rainfall, Thunderstorm, Flood, Heatwave, Fog, DustStorm, StrongWind | `classification/classifier.py` |
| **Semantic Deduplicator** | Recognizes that "water everywhere near the station" and "road flooded by the railway" are the same event | `all-MiniLM-L6-v2` Sentence Transformers, Haversine distance gate, time-window gate, `pgvector` cosine similarity |
| **Credibility Verifier** | Scores each report by blending four signals into one trust value | Text plausibility **0.30**, source reliability **0.20**, location consistency **0.25**, physical plausibility **0.25**, checked against India limits, live OpenWeatherMap and station deltas, and a combined Open-Meteo + NASA POWER climatology envelope |
| **Risk Predictor** | Rates every live district and station as `low`, `moderate`, or `high` risk | `GradientBoostingClassifier` (`risk-gb-v1`), via `POST /api/v1/ai/predict-risk` and `GET /api/v1/ai/live-risk-overview` |
| **72h Hazard Forecaster** | Gives calibrated probabilities for `heavy_rainfall`, `extreme_heat`, `extreme_cold`, and `strong_winds` at 24h, 48h, and 72h | `GradientBoostingClassifier` + `CalibratedClassifierCV` (`hazard-cal-v1`) |
| **Advisory Engine** | Issues alerts from deterministic meteorological thresholds, each with explicit `issued_by` and `data_source` provenance | `backend/app/services/advisory_engine.py` |

The advisory engine is deliberately rule-based rather than ML. When an alert reaches the public, you should be able to point at the exact threshold that triggered it.

---

## Measured Results

Every number below comes from an actual evaluation run, not an estimate.

| Module | Protocol | Result |
|--------|----------|--------|
| Disaster Classifier (`char_ngram_linear_svc`) | 7,010 deduplicated messages, 5 seeds | Accuracy **0.8061 ± 0.0074**, Macro-F1 **0.7498 ± 0.0147** |
| Semantic Deduplicator (`sbert_with_gates`) | 700 unseen-paraphrase test pairs | F1 **1.0000**, ROC-AUC **1.0000** |
| Kafka Pipeline | Load test at 10 and 200 msgs/s, 10s each | **0.0% loss**, p99 latency **3.35 ms** at 200 msgs/s |
| NASA POWER vs Open-Meteo | 54,795 paired city-days | Mean temperature **r = 0.9636**, MAE **1.2368 °C** |
| Credibility Verifier | Open-Meteo + NASA POWER ablation, 5 seeds | Accuracy **0.9678 ± 0.0024**, FPR **0.0226**, a **32.3% relative FPR reduction** versus Open-Meteo alone |
| Risk Predictor (`risk-gb-v1`) | Chronological test 2023-2024 (n = 21,930) | Accuracy **0.9595**, Macro-F1 **0.9152** |
| 72h Hazard Forecaster (`hazard-cal-v1`) | Chronological test 2023-2024 (n = 10,950 / 10,920) | 24h ROC-AUC: rain **0.9200**, heat **0.9923**, cold **0.9942**, wind **0.9744** |

Note that the forecasters are tested chronologically, training on earlier years and testing on 2023-2024, so the scores reflect predicting the future rather than memorizing the past.

---

## Tech Stack

| Layer | Technologies |
|-------|--------------|
| Frontend | Next.js 14 (App Router), TypeScript, Tailwind CSS, Leaflet with a 36-unit India GeoJSON synoptic map, Recharts, Tufte-style SVG small multiples, WebSocket live alerts, light and dark themes, English and Hindi toggle |
| Backend | FastAPI (Python 3.12), SQLAlchemy 2.0, Alembic, Pydantic v2, APScheduler, JWT `httpOnly` cookies with CSRF protection, bcrypt, SlowAPI |
| Streaming and Messaging | Apache Kafka + Zookeeper, Eclipse Mosquitto MQTT broker (TLS on 8883, with bridge), Redis pub/sub |
| Databases | PostgreSQL 16 with PostGIS, TimescaleDB, and `pgvector` |
| Containerization | 10-service Docker Compose stack: `postgres`, `zookeeper`, `kafka`, `kafka-ui`, `mosquitto`, `redis`, `backend`, `frontend`, `consumer`, `mqtt-bridge` |

---

## Quick Start

### Prerequisites
- Docker Desktop 4.x or newer
- Python 3.12+ (optional, for local experiments and the Arduino bridge)
- Node.js 18+ (optional, for local frontend development)

### 1. Clone and configure
```bash
git clone https://github.com/SURAJJJJJ11111/realtime-national-weather-platfrom.git
cd realtime-national-weather-platfrom
cp .env.example .env
# Open .env and add your OPENWEATHER_API_KEY
```

### 2. Launch everything
```bash
docker compose up -d
```
If Kafka fails on the very first startup after a reboot, run `docker compose up -d` once more.

Confirm all 10 containers are up:
```bash
docker compose ps
```

### 3. Seed stations and create Kafka topics (first time only)
Database tables migrate automatically when the backend starts. To load initial stations, demo users, and Kafka topics:
```powershell
docker cp scripts/seed.py nwip_backend:/tmp/seed.py
docker exec -e PYTHONPATH=/app nwip_backend python /tmp/seed.py
docker exec nwip_backend rm -f /tmp/seed.py
.\scripts\create_topics.ps1
```

**Demo logins after seeding**

| Role | Email | Password |
|------|-------|----------|
| Admin | `admin@nwip.dev` | `Admin@12345` |
| Moderator | `mod@nwip.dev` | `Mod@12345` |

These are for local demos only. Change them before exposing the platform anywhere public.

### 4. Explore

| Page / Service | URL |
|----------------|-----|
| Overview and Synoptic Map | http://localhost:3000 |
| Full-Screen India Map | http://localhost:3000/map |
| Weather Events | http://localhost:3000/events |
| Alerts and Advisories | http://localhost:3000/alerts |
| Stations and NASA POWER Comparison | http://localhost:3000/station |
| ML Predictions and 72h Forecasting | http://localhost:3000/predictions |
| Citizen Report Form | http://localhost:3000/report |
| Moderator / Admin Console | http://localhost:3000/admin |
| API Docs (Swagger) | http://localhost:8000/api/v1/docs |
| Health Check | http://localhost:8000/api/v1/health |
| Kafka UI | http://localhost:8080 |

---

## Optional Workflows

**Stream live Arduino data**
```bash
python scripts/arduino_serial_bridge.py
# Or specify the port explicitly:
python scripts/arduino_serial_bridge.py --port COM5 --baud 9600
```

**Re-run the NASA POWER experiments and retrain the models**
```bash
python experiments/fetch_nasa_power.py
python experiments/eval_nasa_cross_dataset.py
docker exec nwip_backend python /ai-engine/risk_prediction/train.py
docker exec nwip_backend python /ai-engine/risk_prediction/train_forecaster.py
```

**Run the verification tests**
```bash
docker exec nwip_backend python -m pytest tests/test_ai.py tests/test_health.py tests/test_nasa_power.py -v
```

**Shut down**
```bash
# Recommended: keeps your database volume, stations, and weather data
docker compose down

# Full reset: deletes the postgres_data volume, so seed.py must be run again
docker compose down -v
```

---

## Project Structure

```
national-weather-platform/
├── frontend/          Next.js 14 app: map, charts, alerts, admin console
├── backend/           FastAPI services, scheduler, advisory and forecast logic
├── ai-engine/         Classifier, deduplicator, verifier, risk predictor, 72h forecaster
├── data-pipeline/     Kafka producers and consumers, MQTT bridge
├── experiments/       NASA POWER and Open-Meteo fetchers, cross-dataset evaluation
├── results/           Measured evaluation JSONs and experiment figures
├── report_figures/    UI screenshots and publication figures
├── infrastructure/    Docker configs and database init scripts
├── docs/              Architecture, API, and NASA POWER integration docs
├── scripts/           Seeding, Kafka topics, Arduino USB serial bridge
└── docker-compose.yml 10-service container orchestration
```

---

## External API Setup

**OpenWeatherMap** (required for live district data)
1. Register at https://openweathermap.org/api
2. Generate an API key
3. Set `OPENWEATHER_API_KEY=your_key` in `.env`

No key? The platform still runs, falling back to clearly labeled simulated data. NASA POWER and Open-Meteo need no key at all.

---

## License

Academic and capstone use only.
