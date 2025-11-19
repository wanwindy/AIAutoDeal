"""
Simple service container wiring dependencies for the API layer.
"""

from __future__ import annotations

from functools import lru_cache

from aiautodeal.adapters import PaperBrokerClient
from aiautodeal.adapters.ai import AIClient, NewAPIClient
from aiautodeal.events import EventBus
from aiautodeal.execution.orchestrator import ExecutionOrchestrator
from aiautodeal.risk.engine import RiskEngine
from aiautodeal.config import settings


@lru_cache
def get_event_bus() -> EventBus:
    return EventBus(enabled=False)


@lru_cache
def get_risk_engine() -> RiskEngine:
    return RiskEngine()


@lru_cache
def get_execution_orchestrator() -> ExecutionOrchestrator:
    """
    Create orchestrator with broker client decided by configuration.

    Default remains stub PaperBroker when BROKER_TYPE is not set or equals 'stub'.
    Otherwise uses the broker factory (Alpaca / CCXT exchanges, etc.).
    """
    try:
        if settings.brokers.broker_type in ("stub", "paper"):
            client = PaperBrokerClient()
        else:
            # Lazy import to avoid importing optional heavy deps unless needed
            from aiautodeal.adapters.broker.factory import get_broker_client

            client = get_broker_client(settings.brokers.broker_type)
    except Exception as e:
        # 对于真实交易所配置，不要静默降级，直接抛出以便用户发现并修复配置/连接问题
        if settings.brokers.broker_type not in ("stub", "paper"):
            raise
        # 仅在使用 stub/paper 时允许降级，保持本地开发不受阻
        client = PaperBrokerClient()
    return ExecutionOrchestrator(broker_client=client, event_bus=get_event_bus())


@lru_cache
def get_ai_client() -> AIClient:
    """
    Get AI client instance.

    Returns:
        AIClient configured based on settings (currently NewAPIClient)

    Note:
        This factory can be extended to support multiple providers:
        - NewAPI (OpenAI-compatible)
        - OpenAI (native)
        - Anthropic (Claude)
    """
    return NewAPIClient()
