"""Hermes Bridge — Python integration bridge for Hermes Agent.

Connects Hermes (standalone agent) to the Personal AI Platform via Kafka.
"""

import asyncio
import json
import logging
import os
from typing import Any, Dict, Generator, Optional

try:
    from kafka import KafkaProducer, KafkaConsumer
    KAFKA_AVAILABLE = True
except ImportError:
    KAFKA_AVAILABLE = False

LOGGER = logging.getLogger(__name__)

DEFAULT_BROKERS = os.getenv("KAFKA_BROKERS", "localhost:9092")


class HermesBridge:
    """
    Bridge between Hermes Agent and Personal AI Platform.
    
    Usage:
        bridge = HermesBridge()
        bridge.send_task({"intent": "research", "prompt": "..."})
        for result in bridge.consume_results():
            print(result)
    """

    def __init__(self, kafka_brokers: str = None):
        self.brokers = kafka_brokers or DEFAULT_BROKERS
        self._producer = None
        self._consumer = None

    def _get_producer(self) -> Any:
        if not KAFKA_AVAILABLE:
            LOGGER.warning("kafka-python not installed. Producer disabled.")
            return None
        if self._producer is None:
            self._producer = KafkaProducer(
                bootstrap_servers=self.brokers,
                value_serializer=lambda v: json.dumps(v).encode("utf-8"),
            )
        return self._producer

    def send_task(self, task: Dict[str, Any]) -> bool:
        """Send a task to the orchestrator via Kafka."""
        producer = self._get_producer()
        if producer is None:
            return False
        try:
            producer.send("orchestrator.tasks", task)
            producer.flush()
            LOGGER.info(f"Hermes task sent: {task.get('intent', 'unknown')}")
            return True
        except Exception as e:
            LOGGER.error(f"Failed to send task: {e}")
            return False

    def consume_results(self, timeout_ms: int = 1000) -> Generator[Dict[str, Any], None, None]:
        """Consume results from the orchestrator."""
        if not KAFKA_AVAILABLE:
            LOGGER.warning("kafka-python not installed. Consumer disabled.")
            return
        try:
            consumer = KafkaConsumer(
                "orchestrator.results",
                bootstrap_servers=self.brokers,
                value_deserializer=lambda v: json.loads(v.decode("utf-8")),
                consumer_timeout_ms=timeout_ms,
                auto_offset_reset="latest",
                group_id="hermes-bridge",
            )
            for msg in consumer:
                yield msg.value
        except Exception as e:
            LOGGER.error(f"Consumer error: {e}")

    def close(self):
        if self._producer:
            self._producer.close()


# ═══════════════════════════════════════════════════════════════
# Async wrapper for FastAPI / asyncio contexts
# ═══════════════════════════════════════════════════════════════

class AsyncHermesBridge:
    """Async wrapper for HermesBridge."""

    def __init__(self, kafka_brokers: str = None):
        self._bridge = HermesBridge(kafka_brokers)

    async def send_task(self, task: Dict[str, Any]) -> bool:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._bridge.send_task, task)

    def close(self):
        self._bridge.close()
