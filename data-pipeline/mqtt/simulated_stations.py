"""
Simulated IoT station publisher — sends MQTT messages to Mosquitto broker.
Mimics ESP32 weather stations for testing without physical hardware.

Usage:
  python data-pipeline/mqtt/simulated_stations.py

This creates a background publisher for all demo stations defined in the seed data.
"""
import os
import sys
import time
import json
import random
import structlog
import paho.mqtt.client as mqtt
from datetime import datetime, timezone

logger = structlog.get_logger()

MQTT_TOPIC = "weather/station/data"

SIMULATED_STATIONS = [
    {"station_id": "PB001", "latitude": 30.90, "longitude": 75.85,
     "base_temp": 28, "base_humidity": 70, "state": "Punjab"},
    {"station_id": "MH001", "latitude": 18.96, "longitude": 72.82,
     "base_temp": 30, "base_humidity": 80, "state": "Maharashtra"},
    {"station_id": "DL001", "latitude": 28.56, "longitude": 77.10,
     "base_temp": 32, "base_humidity": 55, "state": "Delhi"},
    {"station_id": "RJ001", "latitude": 26.91, "longitude": 75.79,
     "base_temp": 42, "base_humidity": 30, "state": "Rajasthan"},
    {"station_id": "TN001", "latitude": 13.06, "longitude": 80.28,
     "base_temp": 29, "base_humidity": 75, "state": "Tamil Nadu"},
]


def _build_payload(station: dict) -> dict:
    temp = round(station["base_temp"] + random.uniform(-2, 4), 1)
    return {
        "station_id": station["station_id"],
        "temperature": temp,
        "humidity": min(100, station["base_humidity"] + random.randint(-10, 10)),
        "pressure": round(1013 + random.uniform(-8, 5), 1),
        "rain": random.random() < 0.25,
        "rain_mm": round(random.uniform(0.5, 15), 2) if random.random() < 0.25 else 0.0,
        "wind_speed": round(random.uniform(5, 40), 1),
        "wind_direction": random.randint(0, 359),
        "latitude": station["latitude"],
        "longitude": station["longitude"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "is_simulated": True,
    }


def run_simulator(interval_seconds: int = 60):
    broker_host = os.getenv("MQTT_BROKER_HOST", "localhost")
    broker_port = int(os.getenv("MQTT_BROKER_PORT", "1883"))

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="nwip_simulator")

    def on_connect(cl, userdata, flags, reason_code, properties):
        if reason_code == 0:
            logger.info("mqtt.simulator.connected", broker=broker_host)
        else:
            logger.error("mqtt.simulator.connect_failed", code=reason_code)

    client.on_connect = on_connect
    client.connect(broker_host, broker_port, keepalive=60)
    client.loop_start()

    logger.info(
        "mqtt.simulator.starting",
        stations=len(SIMULATED_STATIONS),
        interval_seconds=interval_seconds,
    )

    try:
        while True:
            for station in SIMULATED_STATIONS:
                payload = _build_payload(station)
                topic = f"weather/station/{station['station_id']}"
                result = client.publish(topic, json.dumps(payload), qos=1)
                if result.rc == mqtt.MQTT_ERR_SUCCESS:
                    logger.debug(
                        "mqtt.published",
                        station_id=station["station_id"],
                        temp=payload["temperature"],
                    )
                else:
                    logger.warning("mqtt.publish_failed", station_id=station["station_id"])
            time.sleep(interval_seconds)
    except KeyboardInterrupt:
        logger.info("mqtt.simulator.stopping")
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    run_simulator()
