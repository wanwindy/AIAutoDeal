"""
Simplified Kafka-backed event bus abstraction.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Callable

from kafka import KafkaConsumer, KafkaProducer

from aiautodeal.config import settings

logger = logging.getLogger(__name__)


class EventBus:
    """
    Lightweight wrapper around Kafka producer/consumer for publishing events.
    When Kafka is unavailable, it falls back to in-memory logging to keep the
    development workflow unblocked.
    """

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled
        self.producer: KafkaProducer | None = None
        if enabled:
            try:
                self.producer = KafkaProducer(
                    bootstrap_servers=settings.kafka.bootstrap_servers,
                    client_id=settings.kafka.client_id,
                    value_serializer=lambda v: json.dumps(v).encode("utf-8"),
                )
            except Exception as exc:  # pragma: no cover - defensive
                logger.warning("Falling back to logging event bus due to error: %s", exc)
                self.enabled = False

    def publish(self, topic: str, payload: dict[str, Any]) -> None:
        logger.debug("Publishing event topic=%s payload=%s", topic, payload)
        if self.enabled and self.producer:
            self.producer.send(topic, payload)
            self.producer.flush()
        else:
            logger.info("Event bus disabled - topic=%s payload=%s", topic, payload)


def build_consumer(topic: str, group_id: str, value_deserializer: Callable[[bytes], Any] | None = None) -> KafkaConsumer:
    return KafkaConsumer(
        topic,
        bootstrap_servers=settings.kafka.bootstrap_servers,
        group_id=group_id,
        auto_offset_reset="latest",
        enable_auto_commit=False,
        value_deserializer=value_deserializer or (lambda v: json.loads(v.decode("utf-8"))),
    )
