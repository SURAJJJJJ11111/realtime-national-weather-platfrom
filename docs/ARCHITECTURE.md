# National Weather Intelligence Platform — Architecture

## System Overview

The NWIP collects weather data from three primary sources, processes it through
a Kafka-based streaming pipeline, verifies it using AI, and displays the results
on a real-time interactive India weather map.

## Component Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                        DATA SOURCES                              │
├──────────────┬──────────────────┬──────────────────────────────┤
│ Weather APIs │  Citizen Reports  │   IoT Stations (MQTT/ESP32)  │
│ (OpenWeather │  (HTTP POST)      │   Mosquitto Broker           │
│  WeatherAPI) │                   │                              │
└──────┬───────┴────────┬─────────┴──────────┬───────────────────┘
       │                │                     │
       ▼                ▼                     ▼
┌──────────────────────────────────────────────────────────┐
│                    KAFKA CLUSTER                          │
│  weather.api  weather.citizen  weather.sensor            │
│  weather.verified  weather.alert  weather.social         │
└──────────────────────┬───────────────────────────────────┘
                       │
                       ▼
┌──────────────────────────────────────────────────────────┐
│                PROCESSING PIPELINE                        │
│  Validation → Cleaning → Normalization                   │
│  → Duplicate Detection (pgvector cosine similarity)      │
│  → AI Verification (credibility scoring)                 │
│  → Event Classification (TF-IDF + LogReg)               │
└──────────────────────┬───────────────────────────────────┘
                       │
                       ▼
┌──────────────────────────────────────────────────────────┐
│              PostgreSQL + PostGIS + pgvector              │
│              TimescaleDB for sensor time-series          │
└──────────────────────┬───────────────────────────────────┘
                       │
          ┌────────────┴──────────────┐
          ▼                           ▼
┌─────────────────┐        ┌──────────────────────┐
│  FastAPI REST   │        │  WebSocket Hub       │
│  + OpenAPI docs │        │  (real-time updates) │
└────────┬────────┘        └──────────┬───────────┘
         │                            │
         └────────────┬───────────────┘
                      ▼
         ┌────────────────────────────┐
         │      Next.js Frontend      │
         │  Public Map | Admin Panel  │
         │  Analytics | Report Form   │
         └────────────────────────────┘
```

## AI Pipeline

| Module | Algorithm | Input | Output |
|--------|-----------|-------|--------|
| Event Classification | TF-IDF + Logistic Regression | Report description | Category + confidence |
| Credibility Verification | Weighted scoring | Text + location + API readings | Score 0-1 + outcome |
| Duplicate Detection | Sentence Transformers + cosine | Description embedding | Similarity score + match IDs |
| Risk Prediction | (Phase 7 - experimental) | Weather features | Risk level |

## Database Extensions

- **PostGIS**: Spatial indexing, nearby-station queries, GeoJSON generation
- **pgvector**: Semantic embedding storage and similarity search
- **TimescaleDB**: Sensor reading hypertables and time-series aggregation

## Security

- JWT Bearer tokens (60-min expiry, refresh not yet implemented)
- Role-based access control: citizen | moderator | administrator
- bcrypt password hashing
- Input validation via Pydantic v2
- CORS whitelist
- File upload validation and size limits
- Audit log for all moderation actions
