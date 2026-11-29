"""
Fetch and store real hourly weather API readings from Open-Meteo
into weather_api_readings (is_simulated = false) for Phase 4 pairing.
"""
import argparse
import os
from datetime import datetime, timezone
import requests
from sqlalchemy import create_engine, text

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://nwip:nwip_secret@localhost:5432/nwip_db")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--city", default="Delhi")
    parser.add_argument("--lat", type=float, default=28.6139)
    parser.add_argument("--lon", type=float, default=77.2090)
    args = parser.parse_args()

    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": args.lat,
        "longitude": args.lon,
        "hourly": "temperature_2m,relative_humidity_2m,surface_pressure,wind_speed_10m,precipitation",
        "past_days": 7,
        "forecast_days": 1,
        "timezone": "UTC",
    }
    r = requests.get(url, params=params, timeout=30)
    r.raise_for_status()
    hourly = r.json()["hourly"]

    engine = create_engine(DATABASE_URL)
    inserted = 0
    with engine.begin() as conn:
        for ts, temp, hum, pres, wind, prec in zip(
            hourly["time"],
            hourly["temperature_2m"],
            hourly["relative_humidity_2m"],
            hourly["surface_pressure"],
            hourly["wind_speed_10m"],
            hourly["precipitation"],
        ):
            dt = datetime.fromisoformat(ts).replace(tzinfo=timezone.utc)
            conn.execute(
                text("""
                    INSERT INTO weather_api_readings
                    (id, source_name, location_name, country, latitude, longitude,
                     temperature, humidity, pressure, wind_speed, precipitation,
                     is_simulated, recorded_at, created_at)
                    VALUES
                    (gen_random_uuid(), 'Open-Meteo', :city, 'IN', :lat, :lon,
                     :temp, :hum, :pres, :wind, :prec, false, :dt, NOW())
                """),
                {"city": args.city, "lat": args.lat, "lon": args.lon, "temp": temp, "hum": hum, "pres": pres, "wind": wind, "prec": prec, "dt": dt},
            )
            inserted += 1
    print(f"Stored {inserted} real hourly Open-Meteo readings for {args.city} (is_simulated=false).")


if __name__ == "__main__":
    main()
