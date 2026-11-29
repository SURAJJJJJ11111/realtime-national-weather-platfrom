# National Weather Intelligence Platform
### SIH26069 | Capstone Project

A centralized, AI-powered weather intelligence platform that collects weather
data from APIs, IoT sensors, and citizen reports; verifies it with machine
learning; and displays it on a real-time India weather map.

---

## Quick Start

### Prerequisites
- Docker Desktop 4.x+
- Node.js 18+ (for local frontend development)
- Python 3.12+ (for local backend development)

### 1. Clone and configure

```bash
git clone <repo-url>
cd national-weather-platform
cp .env.example .env
# Edit .env and add your OPENWEATHER_API_KEY
```

### 2. Start all services

```bash
docker compose up --build
```

### 3. Create Kafka topics (once, after Kafka is healthy)

```powershell
# Windows
.\scripts\create_topics.ps1
```

### 4. Access the platform

| Service | URL |
|---------|-----|
| Frontend | http://localhost:3000 |
| API Docs | http://localhost:8000/api/v1/docs |
| Health | http://localhost:8000/api/v1/health |
| Kafka UI | http://localhost:8080 |

---

## Project Structure

```
national-weather-platform/
├── frontend/          # Next.js 14, TypeScript, Tailwind CSS
├── backend/           # FastAPI, Python 3.12
├── ai-engine/         # ML models and training scripts
├── data-pipeline/     # Kafka producers/consumers, MQTT bridge
├── infrastructure/    # Docker configs, DB init scripts
├── docs/              # Architecture and API docs
└── scripts/           # Setup and utility scripts
```

## Development Phases

| Phase | Status | Description |
|-------|--------|-------------|
| 1 — Project Setup | ✅ Done | Repo structure, Docker, services |
| 2 — Database & Auth | 🔄 Next | Schema, migrations, JWT auth |
| 3 — Data Ingestion | ⏳ | Weather API, Citizens, Kafka |
| 4 — AI Modules | ⏳ | Classification, Verification, Dedup |
| 5 — Dashboard | ⏳ | Public UI, India map |
| 6 — Admin | ⏳ | Moderation, Station monitoring |
| 7 — Real-time | ⏳ | WebSockets, Alerts |
| 8 — Testing | ⏳ | Tests, Deployment |

## External API Setup

### OpenWeatherMap (required for live data)
1. Register at https://openweathermap.org/api
2. Get a free API key
3. Set `OPENWEATHER_API_KEY=your_key` in `.env`

Without an API key the platform uses simulated data (clearly labeled).

## License
Academic / Capstone use only.
