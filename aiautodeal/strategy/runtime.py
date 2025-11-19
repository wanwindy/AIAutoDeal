"""
Strategy runtime orchestrating feature pipelines and signal generation.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import pandas as pd

from aiautodeal.events import EventBus, SignalDirection, SignalIntent
from aiautodeal.config import settings

logger = logging.getLogger(__name__)


FeatureBuilder = Callable[[pd.DataFrame], dict[str, float]]
SignalGenerator = Callable[[dict[str, float]], tuple[SignalDirection, float, float]]


@dataclass
class StrategySpec:
    model_id: str
    account_id: str
    symbols: list[str]
    feature_builder: FeatureBuilder
    signal_generator: SignalGenerator


class StrategyRuntime:
    def __init__(self, event_bus: EventBus) -> None:
        self.event_bus = event_bus

    def run(self, spec: StrategySpec, market_data: pd.DataFrame) -> SignalIntent | None:
        """
        Execute a single pass of strategy: compute features, produce signal, publish intent.
        """
        if market_data.empty:
            logger.warning("Skipping strategy run; no market data")
            return None

        features = spec.feature_builder(market_data)
        direction, target_qty, confidence = spec.signal_generator(features)

        logger.info(
            "Strategy generated signal model_id=%s symbol=%s direction=%s qty=%s confidence=%s",
            spec.model_id,
            spec.symbols[0],
            direction,
            target_qty,
            confidence,
        )

        intent = SignalIntent(
            model_id=spec.model_id,
            account_id=spec.account_id,
            symbol=spec.symbols[0],
            direction=direction,
            target_quantity=target_qty,
            max_slippage_bps=settings.execution.default_max_slippage_bps,
            ttl_ms=settings.execution.default_ttl_ms,
            features=features,
            metadata={"confidence": confidence},
        )
        self.event_bus.publish(settings.kafka.signal_topic, intent.model_dump())
        return intent


def moving_average_feature(window_short: int = 20, window_long: int = 50) -> FeatureBuilder:
    def builder(df: pd.DataFrame) -> dict[str, float]:
        close = df["close"]
        return {
            f"ma_{window_short}": close.rolling(window_short).mean().iloc[-1],
            f"ma_{window_long}": close.rolling(window_long).mean().iloc[-1],
        }

    return builder


def crossover_signal(threshold: float = 0.001) -> SignalGenerator:
    def generator(features: dict[str, float]) -> tuple[SignalDirection, float, float]:
        short_ma = features.get("ma_20", 0.0)
        long_ma = features.get("ma_50", 0.0)
        diff = short_ma - long_ma
        if diff > threshold:
            return SignalDirection.LONG, 10.0, abs(diff)
        if diff < -threshold:
            return SignalDirection.SHORT, -10.0, abs(diff)
        return SignalDirection.FLAT, 0.0, 0.0

    return generator
