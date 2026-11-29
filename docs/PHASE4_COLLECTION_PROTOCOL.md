# Phase 4: Real Data Collection Protocol

## 1. Physical ESP32 Station Setup (No Simulator)
- **Hardware:** ESP32-DevKitC + BME280 (temperature, humidity, pressure) + optional anemometer/rain gauge
- **Broker:** `mosquitto` TLS port `8883`
- **Credentials:** `username = esp32_01`, `password = Esp32StationPass123!` (from `infrastructure/docker/passwd`), CA cert `infrastructure/docker/certs/ca.crt`
- **Topic:** `weather/station/ESP32_01`
- **Sampling Interval:** 60 seconds (logged continuously for >= 7 days)
- **Database Registration:** Insert station row with `is_simulated = false` in `stations` table.
- **Payload Schema:**
  ```json
  {
    "station_id": "ESP32_01",
    "temperature": 29.4,
    "humidity": 62.1,
    "pressure": 1009.8,
    "wind_speed": 6.2,
    "rain": false,
    "timestamp": "2026-11-29T09:00:00Z"
  }
  ```

## 2. Citizen Report Collection & Labelling Guide (>= 300 reports)
Collect real citizen reports via `/report` (friends/classmates) and export to CSV with columns: `id,message,annotator_1,annotator_2`.

### Category Definitions
- `floods`: Rising/standing water, submerged roads/buildings, river overflow.
- `storm`: Heavy rain with lightning/thunder/squalls, hailstorms, cyclones, strong winds.
- `cold`: Freezing temperatures, frost, snow, dense winter fog/cold wave.
- `earthquake`: Seismic tremors, shaking, aftershocks.
- `fire`: Wildfires, urban/forest fires, smoke plumes.
- `no_hazard`: Normal weather or non-weather civic messages.

Compute inter-annotator agreement (Cohen's kappa):
```bash
python experiments/compute_annotator_agreement.py --input experiments/data/annotated_reports.csv
```

## 3. Hourly API Readings
Run `experiments/collect_hourly_api.py` to log hourly Open-Meteo readings (`is_simulated = false`) for the same city and 7-day period.
