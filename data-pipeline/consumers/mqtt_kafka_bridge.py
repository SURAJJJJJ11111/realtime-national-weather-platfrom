"""
MQTT → Kafka bridge — Phase 3.

Subscribes to Mosquitto MQTT topic  weather/station/+
and forwards each JSON payload to the Kafka topic  weather.sensor

This allows IoT ESP32 devices (and the simulated_stations.py publisher)
to feed data into the same Kafka pipeline as all other sources.

Usage:
    python mqtt_kafka_bridge.py

Environment variables:
    MQTT_HOST          — Mosquitto host (default: localhost)
    MQTT_PORT          — Mosquitto port (default: 1883)
    KAFKA_BOOTSTRAP_SERVERS — e.g. localhost:9092
"""
import sys
import os
import json
import logging
import signal
import time

# ── Path setup ────────────────────────────────────────────────────────────────
_HERE = os.path.dirname(os.path.abspath(__file__))
_PIPELINE_ROOT = os.path.dirname(_HERE)
if _PIPELINE_ROOT not in sys.path:
    sys.path.insert(0, _PIPELINE_ROOT)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("mqtt_kafka_bridge")

MQTT_HOST = os.getenv("MQTT_HOST", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
KAFKA_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
MQTT_TOPIC = "weather/station/+"
KAFKA_TOPIC = "weather.sensor"

_running = True


def on_connect(client, userdata, flags, rc):
    if rc == 0:
        logger.info("Connected to Mosquitto at %s:%d", MQTT_HOST, MQTT_PORT)
        client.subscribe(MQTT_TOPIC)
        logger.info("Subscribed to MQTT topic: %s", MQTT_TOPIC)
    else:
        logger.error("MQTT connection failed with code %d", rc)


def on_message(client, userdata, msg):
    producer = userdata["producer"]
    try:
        payload_str = msg.payload.decode("utf-8")
        payload = json.loads(payload_str)
        logger.debug("MQTT message from %s: %s", msg.topic, payload_str[:120])
        producer.send(KAFKA_TOPIC, payload)
        logger.info("Forwarded station=%s to Kafka %s", payload.get("station_id", "?"), KAFKA_TOPIC)
    except json.JSONDecodeError as e:
        logger.warning("Invalid JSON on MQTT topic %s: %s", msg.topic, e)
    except Exception as e:
        logger.error("Failed to forward MQTT message to Kafka: %s", e)


def on_disconnect(client, userdata, rc):
    if rc != 0:
        logger.warning("Unexpected MQTT disconnect (code %d). Will reconnect.", rc)


def run():
    global _running

    import importlib.util
    import paho.mqtt.client as mqtt
    _spec = importlib.util.spec_from_file_location(
        "nwip_kafka_producer",
        os.path.join(_PIPELINE_ROOT, "kafka", "producer.py"),
    )
    _mod = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_mod)
    NWIPProducer = _mod.NWIPProducer

    producer = NWIPProducer(bootstrap_servers=KAFKA_SERVERS)

    client = mqtt.Client(userdata={"producer": producer})
    client.on_connect = on_connect
    client.on_message = on_message
    client.on_disconnect = on_disconnect

    def _stop(signum, frame):
        global _running
        logger.info("Shutdown signal received.")
        _running = False
        client.disconnect()

    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)

    logger.info("Connecting to Mosquitto at %s:%d ...", MQTT_HOST, MQTT_PORT)
    client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
    client.loop_start()

    try:
        while _running:
            time.sleep(1)
    finally:
        client.loop_stop()
        client.disconnect()
        producer.close()
        logger.info("MQTT-Kafka bridge stopped.")


if __name__ == "__main__":
    run()
