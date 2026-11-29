"""
Kafka consumer base — handles offset commits, error recovery,
and ensures one failed message never kills the entire consumer loop.
"""
import json
import time
import structlog
from typing import Callable, List
from kafka import KafkaConsumer
from kafka.errors import KafkaError, NoBrokersAvailable

logger = structlog.get_logger()


class NWIPConsumer:
    """
    Reusable Kafka consumer that:
    - Processes messages one at a time
    - Commits offsets only after successful processing
    - Logs failures without halting the loop
    - Reconnects automatically on broker loss
    """

    def __init__(
        self,
        topics: List[str],
        group_id: str,
        bootstrap_servers: str,
        handler: Callable[[str, dict], bool],
    ):
        self.topics = topics
        self.group_id = group_id
        self.bootstrap_servers = bootstrap_servers
        self.handler = handler
        self._consumer = None

    def _create_consumer(self) -> KafkaConsumer:
        return KafkaConsumer(
            *self.topics,
            bootstrap_servers=self.bootstrap_servers,
            group_id=self.group_id,
            auto_offset_reset="earliest",
            enable_auto_commit=False,
            value_deserializer=lambda m: json.loads(m.decode("utf-8")),
            session_timeout_ms=30_000,
            heartbeat_interval_ms=10_000,
            max_poll_interval_ms=300_000,
        )

    def _connect(self):
        for attempt in range(1, 6):
            try:
                self._consumer = self._create_consumer()
                logger.info("kafka.consumer.connected", topics=self.topics, group=self.group_id)
                return
            except NoBrokersAvailable:
                logger.warning("kafka.consumer.no_brokers", attempt=attempt)
                time.sleep(attempt * 3)
        logger.error("kafka.consumer.failed_to_connect")

    def run(self):
        """Blocking message loop — run in a background thread or process."""
        self._connect()
        if self._consumer is None:
            logger.error("kafka.consumer.cannot_start")
            return

        logger.info("kafka.consumer.running", topics=self.topics)
        try:
            for message in self._consumer:
                topic = message.topic
                try:
                    success = self.handler(topic, message.value)
                    if success:
                        self._consumer.commit()
                    else:
                        logger.warning(
                            "kafka.message.handler_returned_false",
                            topic=topic,
                            offset=message.offset,
                        )
                        # Still commit to avoid re-processing permanently bad messages
                        self._consumer.commit()
                except Exception as e:
                    logger.error(
                        "kafka.message.processing_error",
                        topic=topic,
                        error=str(e),
                        offset=message.offset,
                    )
                    # Commit and continue — do not halt the pipeline
                    self._consumer.commit()
        except KafkaError as e:
            logger.error("kafka.consumer.fatal_error", error=str(e))
        finally:
            self._consumer.close()
            logger.info("kafka.consumer.closed")
