"""
Base Kafka producer — reused by all data source producers.
Handles serialization, error handling, and retry logic.
"""
import json
import time
import structlog
from typing import Optional
from kafka import KafkaProducer
from kafka.errors import KafkaError, NoBrokersAvailable
from tenacity import retry, stop_after_attempt, wait_exponential

logger = structlog.get_logger()


def _create_producer(bootstrap_servers: str) -> KafkaProducer:
    return KafkaProducer(
        bootstrap_servers=bootstrap_servers,
        value_serializer=lambda v: json.dumps(v, default=str).encode("utf-8"),
        key_serializer=lambda k: k.encode("utf-8") if k else None,
        acks="all",
        retries=3,
        max_in_flight_requests_per_connection=1,
        compression_type="gzip",
    )


class NWIPProducer:
    """
    Thread-safe Kafka producer wrapper.
    Automatically reconnects if the broker is temporarily unavailable.
    """

    def __init__(self, bootstrap_servers: str):
        self.bootstrap_servers = bootstrap_servers
        self._producer: Optional[KafkaProducer] = None
        self._connect()

    def _connect(self):
        for attempt in range(1, 6):
            try:
                self._producer = _create_producer(self.bootstrap_servers)
                logger.info("kafka.producer.connected", broker=self.bootstrap_servers)
                return
            except NoBrokersAvailable:
                logger.warning("kafka.producer.no_brokers", attempt=attempt)
                time.sleep(attempt * 2)
        logger.error("kafka.producer.failed_to_connect")
        self._producer = None

    def send(self, topic: str, value: dict, key: Optional[str] = None) -> bool:
        """
        Send a message to a Kafka topic.
        Returns True on success, False on failure (non-blocking).
        Failed messages are logged but do not stop the pipeline.
        """
        if self._producer is None:
            self._connect()
            if self._producer is None:
                logger.error("kafka.producer.unavailable", topic=topic)
                return False
        try:
            future = self._producer.send(topic, value=value, key=key)
            self._producer.flush(timeout=5)
            record_metadata = future.get(timeout=5)
            logger.debug(
                "kafka.message.sent",
                topic=record_metadata.topic,
                partition=record_metadata.partition,
                offset=record_metadata.offset,
            )
            return True
        except KafkaError as e:
            logger.error("kafka.message.send_failed", topic=topic, error=str(e))
            self._producer = None   # will reconnect on next send
            return False

    def close(self):
        if self._producer:
            self._producer.close()
            logger.info("kafka.producer.closed")
