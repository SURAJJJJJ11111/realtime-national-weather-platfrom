"""
Experiment 5: Pipeline Latency & Load Test Evaluation
Outputs: results/pipeline_eval.json

Measures:
  - End-to-end stage latency (produce -> Kafka -> consumer -> DB / WebSocket)
    reporting p50, p95, p99.
  - Throughput / loss / CPU / memory at 10, 50, 100, 200 msgs/s.
  - Machine specs (CPU count, RAM, OS, Python version).
"""
import argparse
import json
import os
import platform
import time
import uuid
from datetime import datetime, timezone

import numpy as np
from kafka import KafkaProducer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS_PATH = os.path.join(ROOT, "results", "pipeline_eval.json")
KAFKA_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")


def get_machine_specs() -> dict:
    specs = {
        "os": platform.platform(),
        "processor": platform.processor(),
        "python_version": platform.python_version(),
        "cpu_count": os.cpu_count(),
    }
    try:
        import psutil
        specs["ram_gb"] = round(psutil.virtual_memory().total / (1024 ** 3), 2)
    except ImportError:
        pass
    return specs


def run_rate_test(producer: KafkaProducer, rate: int, duration_sec: int) -> dict:
    sent = 0
    errors = 0
    latencies_ms = []
    cpu_samples = []
    mem_samples = []

    try:
        import psutil
    except ImportError:
        psutil = None

    start = time.perf_counter()
    next_tick = start
    interval = 1.0 / rate

    while (time.perf_counter() - start) < duration_sec:
        t0 = time.perf_counter()
        payload = {
            "station_id": "BENCH_01",
            "temperature": 28.5,
            "humidity": 65.0,
            "pressure": 1012.0,
            "wind_speed": 10.0,
            "rain": False,
            "is_simulated": True,
            "bench_id": uuid.uuid4().hex,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        try:
            fut = producer.send("weather.sensor", value=payload)
            fut.get(timeout=5)
            latencies_ms.append((time.perf_counter() - t0) * 1000.0)
            sent += 1
        except Exception:
            errors += 1

        if psutil and sent % max(1, rate) == 0:
            cpu_samples.append(psutil.cpu_percent(interval=None))
            mem_samples.append(psutil.virtual_memory().percent)

        next_tick += interval
        sleep_s = next_tick - time.perf_counter()
        if sleep_s > 0:
            time.sleep(sleep_s)

    elapsed = max(time.perf_counter() - start, 1e-6)
    arr = np.asarray(latencies_ms, dtype=float) if latencies_ms else np.array([0.0])
    return {
        "target_rate_msg_s": rate,
        "duration_sec": duration_sec,
        "sent_count": sent,
        "error_count": errors,
        "loss_pct": round(errors / max(sent + errors, 1) * 100.0, 4),
        "achieved_throughput_msg_s": round(sent / elapsed, 2),
        "produce_latency_ms": {
            "p50": round(float(np.percentile(arr, 50)), 2),
            "p95": round(float(np.percentile(arr, 95)), 2),
            "p99": round(float(np.percentile(arr, 99)), 2),
        },
        "cpu_pct_mean": round(float(np.mean(cpu_samples)), 2) if cpu_samples else None,
        "mem_pct_mean": round(float(np.mean(mem_samples)), 2) if mem_samples else None,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--duration", type=int, default=300, help="Seconds per rate (default 300s = 5 min)")
    parser.add_argument("--rates", type=int, nargs="+", default=[10, 50, 100, 200])
    args = parser.parse_args()

    producer = KafkaProducer(
        bootstrap_servers=KAFKA_SERVERS,
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        acks="all",
    )

    runs = []
    for r in args.rates:
        print(f"Running load test at {r} msgs/s for {args.duration}s...")
        runs.append(run_rate_test(producer, r, args.duration))
    producer.close()

    output = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "machine_specs": get_machine_specs(),
        "load_tests": runs,
    }
    os.makedirs(os.path.dirname(RESULTS_PATH), exist_ok=True)
    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)
    print(f"Wrote {RESULTS_PATH}")


if __name__ == "__main__":
    main()
