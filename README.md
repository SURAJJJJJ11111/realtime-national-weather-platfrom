<div align="center">
National Weather Intelligence Platform
Real-time weather intelligence. Multi-source verification. Predictive analytics.
Smart India Hackathon · SIH26069 · Capstone Research Project
![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?style=flat-square)
![Next.js](https://img.shields.io/badge/Next.js-14-000000?style=flat-square)
![Kafka](https://img.shields.io/badge/Apache_Kafka-Streaming-231F20?style=flat-square)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=flat-square)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat-square)
Overview · Architecture · Research · Quick Start · API
</div>
---
Overview
Weather observations are only as useful as their reliability. NWIP brings live meteorological observations, physical sensor readings, historical climate records and citizen-reported hazards into a single platform for India.
Rather than treating every incoming observation as equally trustworthy, the system combines machine learning, geographic and temporal constraints, historical climatology and physical plausibility checks to assess incoming reports. An interactive dashboard presents current conditions, weather advisories and probabilistic hazard forecasts.
Geographic coverage	Historical observations	Forecast horizons	Infrastructure
749 districts	109,590 source records	24 / 48 / 72 hours	10 containerized services
Historical coverage comprises 54,795 paired city-days from two sources across 15 cities, not historical observations for all 749 districts.
What the platform does
Capability	Implementation
Live weather monitoring	Rotating OpenWeatherMap polling across the 749-district catalog, with API quota controls
Physical IoT telemetry	Arduino UNO and DHT11, streaming temperature and humidity over USB serial every five seconds
Citizen hazard reporting	Photo-enabled reports, metadata stripping, asynchronous processing and live event updates
Semantic duplicate detection	Sentence Transformers, geographic and temporal gates, and pgvector similarity search
Credibility assessment	Weighted evidence fusion using live observations and dual-source historical climatology
Current risk assessment	Gradient boosting for low, moderate and high risk categories
Hazard forecasting	Calibrated probabilities for heavy rainfall, extreme heat, extreme cold and strong winds
Operational advisories	Deterministic meteorological thresholds with explicit source provenance
System architecture
```mermaid
flowchart TD
    A[OpenWeatherMap] --> B[Scheduled Poller]
    C[Arduino UNO + DHT11] --> D[USB Serial Bridge]
    E[Simulated IoT Nodes] --> F[MQTT Broker / Bridge]
    G[Citizen Reports] --> K[Apache Kafka]
    F --> K
    K --> H[Stream Consumer]
    H --> I[Classification / Deduplication / Verification]
    I --> P[(PostgreSQL)]
    B --> P
    D --> J[FastAPI Ingestion]
    J --> P
    N[NASA POWER] --> L[Historical Climatology]
    M[Open-Meteo] --> L
    L --> I
    P --> R[Risk / Forecast / Advisory Services]
    P --> S[FastAPI + WebSocket]
    R --> S
    S --> T[Next.js Dashboard]
```
The diagram is a logical overview, not a deployment-level wiring specification. Physical Arduino telemetry and simulated MQTT telemetry are distinct ingestion paths.
Data sources
Source	Coverage / cadence	Role
OpenWeatherMap	749-district catalog; rotating scheduled batches	Current meteorological conditions
Arduino UNO + DHT11	`ARDUINO_01`; five-second readings	Physical temperature and humidity telemetry
Simulated MQTT nodes	`DL001`, `MH001`, `PB001`, `RJ001`, `TN001`	Controlled pipeline testing
Citizen reports	On submission	Crowdsourced hazard observations
NASA POWER	15 cities, 2015–2024	Historical climatology
Open-Meteo	15 cities, 2015–2024	Independent source comparison and climatology
Simulated stations are explicitly marked `is_simulated = true`; the physical Arduino station is marked `false`. The OpenWeatherMap poller limits requests to 45 per minute and 25,000 per 24 hours. District coverage does not imply simultaneous observations or five-second refreshes for every district.
Intelligence engine
Event classification
Classifies citizen reports into seven weather-event categories: Rainfall, Thunderstorm, Flood, Heatwave, Fog, DustStorm and StrongWind.
Semantic deduplication
Uses `all-MiniLM-L6-v2` sentence embeddings, Haversine distance, time-window constraints and pgvector cosine similarity to identify potentially repeated reports.
Multi-source credibility verification
Combines four evidence components:
Evidence	Weight
Text plausibility	30%
Source reliability	20%
Location consistency	25%
Physical plausibility	25%
Physical plausibility incorporates meteorological limits, live weather and station comparisons, and a combined NASA POWER / Open-Meteo climatology envelope. A credibility score is an assessment, not independent proof that a citizen report is true.
Risk assessment and forecasting
`risk-gb-v1`: GradientBoostingClassifier for current low, moderate and high risk.
`hazard-cal-v1`: GradientBoostingClassifier with CalibratedClassifierCV for 24-, 48- and 72-hour hazard probabilities.
Advisory engine: separate deterministic threshold rules with `issued_by` and `data_source` provenance.
Research and evaluation
The following figures are reported in the supplied project evaluation summary. They are retained here with their experimental scope; they should not be interpreted as independently reproduced results or operational disaster-prediction accuracy.
Experiment	Evaluation protocol	Reported result
Disaster text classification	7,010 deduplicated messages; five seeds; char-ngram Linear SVC	Accuracy 80.61% ± 0.74 pp; macro-F1 0.7498 ± 0.0147
Semantic deduplication	700 unseen-paraphrase test pairs; SBERT with gates	F1 1.0000; ROC-AUC 1.0000
Pipeline benchmark	10 seconds per rate; 10 and 200 messages/s	Reported loss 0%; p99 3.35 ms at 200 messages/s
Historical source agreement	54,795 paired city-days	Temperature correlation 0.9636; MAE 1.2368 °C
Credibility verification	Dual-source ablation; five seeds	Accuracy 96.78% ± 0.24 pp; FPR 2.26%; relative FPR reduction 32.3% vs Open-Meteo only
Current risk classifier	Chronological 2023–2024 test; n = 21,930	Accuracy 95.95%; macro-F1 0.9152
Hazard forecasting	Chronological 2023–2024 test; n = 10,950 / 10,920	24-hour AUC values below
24-hour hazard discrimination
Hazard	ROC-AUC
Heavy rainfall	0.9200
Extreme heat	0.9923
Extreme cold	0.9942
Strong winds	0.9744
Evaluation boundaries
The disaster-text benchmark is not necessarily the same model or dataset as the deployed seven-category classifier.
Perfect duplicate scores on a paraphrase benchmark do not establish perfect performance on real citizen reports.
The short pipeline benchmark does not establish sustained full-stack throughput; confirm its measured path before claiming end-to-end latency.
Cross-source agreement does not establish calibrated physical sensor accuracy. The credibility ablation uses injected errors.
Risk-label provenance, forecast-time feature availability and independent real-world validation must be audited before interpreting model scores as operational forecasting performance.
Experiment scripts and measured outputs are organized under `experiments/` and `results/`.
Technology stack
Layer	Technologies
Interface	Next.js 14, TypeScript, Tailwind CSS, Leaflet, Recharts, SVG visualizations
API and scheduling	FastAPI, Python 3.12, SQLAlchemy 2.0, Alembic, Pydantic v2, APScheduler
Machine learning	scikit-learn, Sentence Transformers
Streaming	Apache Kafka, Zookeeper, Eclipse Mosquitto MQTT, Redis pub/sub
Storage	PostgreSQL 16, PostGIS, TimescaleDB, pgvector
Security	JWT httpOnly cookies, CSRF protection, bcrypt, SlowAPI
Deployment	Docker Compose
Quick start
Requirements
Docker Desktop 4.x or compatible Docker Compose installation. Python 3.12+ is required for local experiments and the Arduino bridge; Node.js 18+ is optional for local frontend development.
1. Clone and configure
```bash
git clone https://github.com/SURAJJJJJ11111/realtime-national-weather-platfrom.git
cd realtime-national-weather-platfrom
cp .env.example .env
```
On PowerShell, use `Copy-Item .env.example .env` instead of `cp` if needed. Set `OPENWEATHER_API_KEY` in `.env`. Obtain a key from OpenWeatherMap. Without a key, the documented fallback is explicitly labeled simulated data. Historical APIs require no key for the documented access method.
2. Start the platform
```bash
docker compose up -d
docker compose ps
```
The stack contains ten services: `postgres`, `zookeeper`, `kafka`, `kafka-ui`, `mosquitto`, `redis`, `backend`, `frontend`, `consumer`, and `mqtt-bridge`.
3. Initialize a fresh development installation
The backend applies database migrations at startup. Run the following PowerShell commands for initial station, demo-user and Kafka topic setup:
```powershell
docker cp scripts/seed.py nwip_backend:/tmp/seed.py
docker exec -e PYTHONPATH=/app nwip_backend python /tmp/seed.py
docker exec nwip_backend rm -f /tmp/seed.py
.\scripts\create_topics.ps1
```
Demo accounts are for local development only. Consult `scripts/seed.py` for credentials; change default credentials before exposing the service publicly.
4. Open the dashboard
Visit localhost:3000.
Interface	Address
Overview	http://localhost:3000
Full-screen map	http://localhost:3000/map
Weather events	http://localhost:3000/events
Alerts and advisories	http://localhost:3000/alerts
Stations and climatology	http://localhost:3000/station
Predictions	http://localhost:3000/predictions
Citizen reporting	http://localhost:3000/report
Administration	http://localhost:3000/admin
Swagger documentation	http://localhost:8000/api/v1/docs
Kafka UI	http://localhost:8080
Hardware integration
Connect an Arduino UNO running the compatible DHT11 serial sketch via USB, then start the serial bridge:
```bash
python scripts/arduino_serial_bridge.py
```
For an explicit Windows serial port:
```bash
python scripts/arduino_serial_bridge.py --port COM5 --baud 9600
```
The bridge registers `ARDUINO_01` and streams temperature and humidity. Pressure, wind and rainfall are not measured by the DHT11 hardware.
API reference
Method	Endpoint	Purpose

GET	`/api/v1/health`	Service health
POST	`/api/v1/weather/refresh-live`	Request live weather refresh
GET	`/api/v1/weather/historical-comparison`	Historical source comparison
POST	`/api/v1/reports`	Submit citizen observation
POST	`/api/v1/ai/predict-risk`	Current risk assessment
GET	`/api/v1/ai/live-risk-overview`	Live risk overview
See the running Swagger interface for request schemas and authentication requirements.
Reproducibility and testing
Historical collection and evaluation:
```bash
python experiments/fetch_nasa_power.py
python experiments/eval_nasa_cross_dataset.py
```
Model training (development environment only; may replace saved model artifacts):
```bash
docker exec nwip_backend python /ai-engine/risk_prediction/train.py
docker exec nwip_backend python /ai-engine/risk_prediction/train_forecaster.py
```
Selected backend tests:
```bash
docker exec nwip_backend python -m pytest tests/test_ai.py tests/test_health.py tests/test_nasa_power.py -v
```
Full CI test command, after installing dependencies and preparing the classifier artifact:
```bash
pytest backend/tests/ ai-engine/tests/ -v --tb=short
```
The classifier requires `ai-engine/trained_models/classifier_v1.joblib`. If absent, inspect and run `ai-engine/classification/train.py` with its required training data and dependencies before testing. No passing CI status is claimed here.
To stop the stack while preserving persistent data:
```bash
docker compose down
```
Avoid `docker compose down -v` unless intentionally resetting the database and other Compose volumes.
Repository layout
```text
realtime-national-weather-platfrom/
├── frontend/          # Dashboard and interactive maps
├── backend/           # APIs, scheduling and advisory services
├── ai-engine/         # Classification, verification and prediction
├── data-pipeline/     # Kafka and MQTT processing
├── experiments/       # Historical collection and evaluation
├── results/           # Experimental outputs
├── report_figures/    # Screenshots and publication figures
├── infrastructure/    # Infrastructure and database initialization
├── docs/              # Technical documentation
├── scripts/           # Hardware bridge and initialization utilities
└── docker-compose.yml # Service orchestration
```
Scope and limitations
NWIP is an academic research prototype, not an official meteorological warning service. Live API coverage, sensor quality and historical data availability constrain its outputs. Physical hardware currently measures temperature and humidity only. Simulated stations and experimental faults must remain distinguishable from real observations. Forecast probabilities and risk labels should not replace official weather advisories or emergency guidance.
License
Academic / capstone use only, as stated in the project documentation. No additional open-source license is asserted.
---
<div align="center">
National Weather Intelligence Platform  
SIH26069 · Applied AI, IoT and Weather Data Engineering
</div>
