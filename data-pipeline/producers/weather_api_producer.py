"""
OpenWeatherMap adapter — fetches current weather for Indian cities.
Publishes readings to the weather.api Kafka topic.

Configuration via environment variables:
  OPENWEATHER_API_KEY — required for live data
  KAFKA_BOOTSTRAP_SERVERS — Kafka broker address

If OPENWEATHER_API_KEY is not set, the collector runs in SIMULATED mode
(clearly labeled) so the full pipeline can be tested without an API key.
"""
import argparse
import importlib.util
import os
import sys
import time
import uuid
import random
import requests
import structlog
from datetime import datetime, timezone
from typing import Optional

_PIPELINE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location(
    "nwip_kafka_producer",
    os.path.join(_PIPELINE_ROOT, "kafka", "producer.py"),
)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
NWIPProducer = _mod.NWIPProducer
TOPIC_API = "weather.api"

logger = structlog.get_logger()

# Key Indian cities to monitor
INDIA_CITIES = [
    {"city": "Mumbai", "state": "Maharashtra", "lat": 18.9647, "lon": 72.8258},
    {"city": "Delhi", "state": "Delhi", "lat": 28.6139, "lon": 77.2090},
    {"city": "Bangalore", "state": "Karnataka", "lat": 12.9716, "lon": 77.5946},
    {"city": "Hyderabad", "state": "Telangana", "lat": 17.3850, "lon": 78.4867},
    {"city": "Chennai", "state": "Tamil Nadu", "lat": 13.0827, "lon": 80.2707},
    {"city": "Kolkata", "state": "West Bengal", "lat": 22.5726, "lon": 88.3639},
    {"city": "Ahmedabad", "state": "Gujarat", "lat": 23.0225, "lon": 72.5714},
    {"city": "Pune", "state": "Maharashtra", "lat": 18.5204, "lon": 73.8567},
    {"city": "Jaipur", "state": "Rajasthan", "lat": 26.9124, "lon": 75.7873},
    {"city": "Ludhiana", "state": "Punjab", "lat": 30.9009, "lon": 75.8573},
    {"city": "Lucknow", "state": "Uttar Pradesh", "lat": 26.8467, "lon": 80.9462},
    {"city": "Bhopal", "state": "Madhya Pradesh", "lat": 23.2599, "lon": 77.4126},
    {"city": "Patna", "state": "Bihar", "lat": 25.5941, "lon": 85.1376},
    {"city": "Bhubaneswar", "state": "Odisha", "lat": 20.2961, "lon": 85.8245},
    {"city": "Guwahati", "state": "Assam", "lat": 26.1445, "lon": 91.7362},
]


def _simulated_reading(city_info: dict) -> dict:
    """
    Generates a clearly-labeled synthetic weather reading for demo/testing.
    Not real-world data.
    """
    base_temp = {
        "Rajasthan": 38, "Gujarat": 35, "Punjab": 28,
        "Delhi": 30, "Maharashtra": 29,
    }.get(city_info["state"], 27)

    return {
        "id": str(uuid.uuid4()),
        "provider": "simulated",
        "is_simulated": True,
        "city": city_info["city"],
        "state": city_info["state"],
        "latitude": city_info["lat"],
        "longitude": city_info["lon"],
        "temperature": round(base_temp + random.uniform(-3, 5), 1),
        "feels_like": round(base_temp + random.uniform(-2, 4), 1),
        "humidity": random.randint(40, 90),
        "pressure": round(1010 + random.uniform(-5, 5), 1),
        "wind_speed": round(random.uniform(5, 30), 1),
        "wind_direction": random.randint(0, 359),
        "rain_1h": round(random.uniform(0, 10), 2) if random.random() < 0.3 else 0.0,
        "weather_condition": random.choice(["Clear", "Clouds", "Rain", "Haze"]),
        "weather_description": "simulated demo data",
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }


def _fetch_openweathermap(api_key: str, city_info: dict) -> Optional[dict]:
    """Fetch current weather from OpenWeatherMap free tier API."""
    url = "https://api.openweathermap.org/data/2.5/weather"
    params = {
        "lat": city_info["lat"],
        "lon": city_info["lon"],
        "appid": api_key,
        "units": "metric",
    }
    try:
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        d = resp.json()
        rain_1h = d.get("rain", {}).get("1h", 0.0)
        ts_iso = datetime.fromtimestamp(d["dt"], tz=timezone.utc).isoformat()
        return {
            "id": str(uuid.uuid4()),
            "provider": "openweathermap",
            "source_name": "OpenWeatherMap",
            "is_simulated": False,
            "city": city_info["city"],
            "location_name": city_info["city"],
            "state": city_info["state"],
            "latitude": d["coord"]["lat"],
            "longitude": d["coord"]["lon"],
            "temperature": d["main"]["temp"],
            "feels_like": d["main"]["feels_like"],
            "humidity": d["main"]["humidity"],
            "pressure": d["main"]["pressure"],
            "wind_speed": round(d["wind"]["speed"] * 3.6, 2),  # m/s -> km/h
            "wind_direction": d["wind"].get("deg"),
            "rain_1h": rain_1h,
            "precipitation": rain_1h,
            "weather_condition": d["weather"][0]["main"],
            "weather_description": d["weather"][0]["description"],
            "icon_code": d["weather"][0]["icon"],
            "recorded_at": ts_iso,
            "timestamp": ts_iso,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        }
    except requests.RequestException as e:
        logger.error("weather_api.fetch_failed", city=city_info["city"], error=str(e))
        return None


def run_collector(interval_seconds: int = 300, once: bool = False):
    """
    Poll all configured cities and publish to weather.api Kafka topic.
    """
    api_key = os.getenv("OPENWEATHER_API_KEY")
    bootstrap_servers = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")

    if not api_key:
        logger.warning(
            "weather_api.no_api_key",
            message="OPENWEATHER_API_KEY not set — running in SIMULATED mode",
        )

    producer = NWIPProducer(bootstrap_servers)

    while True:
        logger.info("weather_api.collection_cycle_start", cities=len(INDIA_CITIES))
        success_count = 0

        for city_info in INDIA_CITIES:
            if api_key:
                reading = _fetch_openweathermap(api_key, city_info)
                if not reading:
                    continue
            else:
                reading = _simulated_reading(city_info)

            sent = producer.send(
                TOPIC_API,
                value=reading,
                key=f"{city_info['state']}_{city_info['city']}",
            )
            if sent:
                success_count += 1

            # Rate limit: OWM free tier = 60 calls/min
            time.sleep(1.1)

        logger.info(
            "weather_api.collection_cycle_done",
            sent=success_count,
            total=len(INDIA_CITIES),
        )
        if once:
            break
        time.sleep(interval_seconds)

    producer.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true", help="Run a single collection cycle and exit")
    parser.add_argument("--interval", type=int, default=300)
    args = parser.parse_args()
    run_collector(interval_seconds=args.interval, once=args.once)
