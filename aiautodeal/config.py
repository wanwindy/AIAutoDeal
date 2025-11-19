"""
Centralized configuration using Pydantic settings.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal, Sequence

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
try:  # Best-effort load .env so nested settings read values reliably
    from dotenv import load_dotenv

    load_dotenv()  # load .env from project root if present
except Exception:
    # If python-dotenv is not installed or fails, we still rely on OS env
    pass


class KafkaSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="KAFKA_")

    bootstrap_servers: str = Field("localhost:9092", description="Kafka bootstrap servers")
    client_id: str = Field("aiautodeal", description="Kafka client identifier")
    security_protocol: Literal["PLAINTEXT", "SSL", "SASL_PLAINTEXT", "SASL_SSL"] = "PLAINTEXT"
    sasl_mechanism: str | None = None
    sasl_username: str | None = None
    sasl_password: str | None = None
    market_topics: Sequence[str] = ("market.bars", "market.quotes")
    signal_topic: str = "strategy.signals"
    order_topic: str = "execution.orders"
    metrics_topic: str = "monitoring.metrics"


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="DATABASE_")

    sync_dsn: str = Field("postgresql+psycopg://aiautodeal:aiautodeal@localhost:5432/aiautodeal")
    async_dsn: str = Field("postgresql+asyncpg://aiautodeal:aiautodeal@localhost:5432/aiautodeal")
    echo: bool = False


class BrokerSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="BROKER_")

    # 券商类型选择：alpaca, binance, okx, bybit, gateio, huobi, ccxt_generic
    broker_type: str = "paper"

    # Alpaca 配置
    alpaca_base_url: str = Field("https://paper-api.alpaca.markets", description="Alpaca REST endpoint")
    alpaca_stream_url: str = Field("wss://stream.data.alpaca.markets/v2/sip", description="Alpaca WebSocket")
    alpaca_api_key: str | None = None
    alpaca_secret_key: str | None = None

    # Binance 配置
    binance_api_key: str | None = None
    binance_secret_key: str | None = None
    binance_testnet: bool = False
    binance_market_type: str = "spot"  # spot, future, delivery

    # OKX 配置
    okx_api_key: str | None = None
    okx_secret_key: str | None = None
    okx_password: str | None = None  # OKX 需要 passphrase
    okx_testnet: bool = False
    okx_market_type: str = "spot"  # spot, swap, futures, option

    # Bybit 配置
    bybit_api_key: str | None = None
    bybit_secret_key: str | None = None
    bybit_testnet: bool = False
    bybit_market_type: str = "spot"  # spot, linear, inverse

    # Gate.io 配置
    gateio_api_key: str | None = None
    gateio_secret_key: str | None = None
    gateio_testnet: bool = False
    gateio_market_type: str = "spot"

    # Huobi 配置
    huobi_api_key: str | None = None
    huobi_secret_key: str | None = None
    huobi_testnet: bool = False
    huobi_market_type: str = "spot"

    # CCXT 通用配置（用于其他交易所）
    ccxt_exchange_id: str | None = None  # 如 'kraken', 'coinbase', 'ftx'
    ccxt_api_key: str | None = None
    ccxt_secret_key: str | None = None
    ccxt_password: str | None = None
    ccxt_testnet: bool = False
    ccxt_market_type: str = "spot"


class MarketDataSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="MARKET_")

    # Massive (formerly Polygon) configuration
    massive_base_url: str = "https://api.massive.com"
    massive_api_key: str | None = None

    # Legacy Polygon fields (kept for backward compatibility in other modules)
    polygon_base_url: str = "https://api.polygon.io"
    polygon_stream_url: str = "wss://socket.polygon.io/stocks"
    polygon_api_key: str | None = None
    bar_interval: Literal["1m", "5m", "1h"] = "1m"


class ExecutionSettings(BaseSettings):
    default_max_slippage_bps: int = 10
    default_ttl_ms: int = 30_000
    reconciliation_interval_sec: int = 5


class RiskSettings(BaseSettings):
    max_leverage: float = 2.0
    max_single_position_pct: float = 0.2
    max_daily_drawdown_pct: float = 5.0
    intent_time_to_live_sec: int = 60


class AISettings(BaseSettings):
    """AI model configuration for signal generation and analysis."""

    model_config = SettingsConfigDict(env_prefix="AI_")

    # NewAPI Configuration
    newapi_api_key: str | None = None
    newapi_base_url: str = "https://newapi.letuzhixing.com/v1"
    newapi_user_id: str | None = None

    # Model Settings
    model_provider: Literal["openai", "anthropic", "newapi"] = "newapi"
    model_name: str = "gpt-3.5-turbo"
    max_tokens: int = 2000
    temperature: float = 0.7
    request_timeout: float = 30.0

    # Feature Flags
    enable_ai_signals: bool = False  # Enable AI-powered signal generation
    enable_ai_risk_analysis: bool = False  # Enable AI-enhanced risk assessment


class AITraderRuntimeSettings(BaseSettings):
    """Runtime configuration for autonomous AI trader loop."""

    model_config = SettingsConfigDict(env_prefix="AI_TRADER_")

    enabled: bool = False
    exchange_id: str = "binance"
    timeframe: str = "1h"
    lookback_bars: int = 120
    poll_interval_sec: int = 300
    min_confidence: float = 0.6
    max_parallel_traders: int = 4


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AIAUTODEAL_", env_nested_delimiter="__")

    environment: Literal["local", "dev", "prod"] = "local"
    api_host: str = "0.0.0.0"
    api_port: int = 8080
    kafka: KafkaSettings = KafkaSettings()
    db: DatabaseSettings = DatabaseSettings()
    brokers: BrokerSettings = BrokerSettings()
    market_data: MarketDataSettings = MarketDataSettings()
    execution: ExecutionSettings = ExecutionSettings()
    risk: RiskSettings = RiskSettings()
    ai: AISettings = AISettings()
    ai_traders: AITraderRuntimeSettings = AITraderRuntimeSettings()


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
