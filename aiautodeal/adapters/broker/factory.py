"""
券商/交易所客户端工厂

根据配置自动创建对应的交易所客户端，支持：
- Alpaca (美股)
- Binance (加密货币)
- OKX (加密货币)
- Bybit (加密货币)
- Gate.io (加密货币)
- Huobi (加密货币)
- 以及 CCXT 支持的 100+ 家交易所
"""

from __future__ import annotations

import logging

from aiautodeal.adapters.broker.base import BrokerClient
from aiautodeal.config import settings

logger = logging.getLogger(__name__)


def get_broker_client(broker_type: str | None = None) -> BrokerClient:
    """
    根据配置创建券商/交易所客户端

    Args:
        broker_type: 券商类型，如果不指定则从配置文件读取
            支持的类型：
            - 'alpaca': Alpaca (美股)
            - 'binance': Binance 现货
            - 'binance_futures': Binance U本位合约
            - 'okx': OKX
            - 'bybit': Bybit
            - 'gateio': Gate.io
            - 'huobi': Huobi (HTX)
            - 'ccxt_generic': CCXT 通用（需配置 exchange_id）

    Returns:
        BrokerClient: 对应的券商客户端实例

    Raises:
        ValueError: 不支持的券商类型或缺少配置

    Example:
        # 使用配置文件中的默认券商
        client = get_broker_client()

        # 显式指定券商
        client = get_broker_client('binance')
        client = get_broker_client('okx')

    配置示例 (.env)：
        # 使用 Binance
        BROKER_TYPE=binance
        BROKER_BINANCE_API_KEY=your_key
        BROKER_BINANCE_SECRET_KEY=your_secret
        BROKER_BINANCE_MARKET_TYPE=spot
        BROKER_BINANCE_TESTNET=False
    """
    broker_type = broker_type or settings.brokers.broker_type

    logger.info(f"Creating broker client for: {broker_type}")

    try:
        if broker_type == "alpaca":
            from aiautodeal.adapters.broker.alpaca import AlpacaClient

            return AlpacaClient()

        elif broker_type == "binance":
            # Binance 现货
            from aiautodeal.adapters.broker.binance import BinanceClient

            return BinanceClient(
                testnet=settings.brokers.binance_testnet,
                market_type=settings.brokers.binance_market_type,
            )

        elif broker_type == "binance_futures":
            # Binance 期货
            from aiautodeal.adapters.broker.binance import BinanceFuturesClient

            return BinanceFuturesClient(
                testnet=settings.brokers.binance_testnet,
            )

        elif broker_type == "okx":
            from aiautodeal.adapters.broker.exchanges import OKXClient

            return OKXClient(
                testnet=settings.brokers.okx_testnet,
                market_type=settings.brokers.okx_market_type,
            )

        elif broker_type == "bybit":
            from aiautodeal.adapters.broker.exchanges import BybitClient

            return BybitClient(
                testnet=settings.brokers.bybit_testnet,
                market_type=settings.brokers.bybit_market_type,
            )

        elif broker_type == "gateio":
            from aiautodeal.adapters.broker.exchanges import GateioClient

            return GateioClient(
                testnet=settings.brokers.gateio_testnet,
                market_type=settings.brokers.gateio_market_type,
            )

        elif broker_type == "huobi":
            from aiautodeal.adapters.broker.exchanges import HuobiClient

            return HuobiClient(
                testnet=settings.brokers.huobi_testnet,
                market_type=settings.brokers.huobi_market_type,
            )

        elif broker_type == "ccxt_generic":
            # CCXT 通用，支持任意交易所
            if not settings.brokers.ccxt_exchange_id:
                raise ValueError(
                    "CCXT generic broker requires BROKER_CCXT_EXCHANGE_ID. "
                    "Example: BROKER_CCXT_EXCHANGE_ID=kraken"
                )

            from aiautodeal.adapters.broker.ccxt_base import CCXTClient

            return CCXTClient(
                exchange_id=settings.brokers.ccxt_exchange_id,
                api_key=settings.brokers.ccxt_api_key,
                api_secret=settings.brokers.ccxt_secret_key,
                password=settings.brokers.ccxt_password,
                testnet=settings.brokers.ccxt_testnet,
                options={"defaultType": settings.brokers.ccxt_market_type},
            )

        else:
            raise ValueError(
                f"Unsupported broker type: {broker_type}. "
                f"Supported types: alpaca, binance, binance_futures, "
                f"okx, bybit, gateio, huobi, ccxt_generic"
            )

    except Exception as e:
        logger.error(f"Failed to create broker client for {broker_type}: {e}")
        raise


def list_supported_exchanges() -> list[str]:
    """
    列出所有 CCXT 支持的交易所

    Returns:
        交易所 ID 列表

    Example:
        exchanges = list_supported_exchanges()
        print(f"CCXT supports {len(exchanges)} exchanges")
        print("Supported exchanges:", exchanges[:10])
    """
    try:
        import ccxt

        return ccxt.exchanges
    except ImportError:
        logger.warning("CCXT not installed, cannot list exchanges")
        return []


def check_exchange_capabilities(exchange_id: str) -> dict[str, bool]:
    """
    检查交易所支持的功能

    Args:
        exchange_id: 交易所 ID（如 'binance', 'okx'）

    Returns:
        功能支持字典，包含：
        - fetchTicker: 支持获取行情
        - fetchOrderBook: 支持获取订单簿
        - fetchTrades: 支持获取成交记录
        - fetchOHLCV: 支持获取K线数据
        - fetchBalance: 支持查询余额
        - createOrder: 支持下单
        - cancelOrder: 支持撤单
        - fetchOrder: 支持查询订单
        - fetchOpenOrders: 支持查询活动订单
        - fetchClosedOrders: 支持查询历史订单
        - fetchMyTrades: 支持查询成交历史
        - fetchPositions: 支持查询持仓（期货）

    Example:
        caps = check_exchange_capabilities('binance')
        if caps['fetchPositions']:
            print("Binance supports futures trading")
    """
    try:
        import ccxt

        if not hasattr(ccxt, exchange_id):
            raise ValueError(f"Unknown exchange: {exchange_id}")

        exchange_class = getattr(ccxt, exchange_id)
        exchange = exchange_class()

        return {
            "fetchTicker": exchange.has.get("fetchTicker", False),
            "fetchOrderBook": exchange.has.get("fetchOrderBook", False),
            "fetchTrades": exchange.has.get("fetchTrades", False),
            "fetchOHLCV": exchange.has.get("fetchOHLCV", False),
            "fetchBalance": exchange.has.get("fetchBalance", False),
            "createOrder": exchange.has.get("createOrder", False),
            "cancelOrder": exchange.has.get("cancelOrder", False),
            "fetchOrder": exchange.has.get("fetchOrder", False),
            "fetchOpenOrders": exchange.has.get("fetchOpenOrders", False),
            "fetchClosedOrders": exchange.has.get("fetchClosedOrders", False),
            "fetchMyTrades": exchange.has.get("fetchMyTrades", False),
            "fetchPositions": exchange.has.get("fetchPositions", False),
        }

    except ImportError:
        logger.warning("CCXT not installed")
        return {}
    except Exception as e:
        logger.error(f"Error checking {exchange_id} capabilities: {e}")
        return {}


__all__ = [
    "get_broker_client",
    "list_supported_exchanges",
    "check_exchange_capabilities",
]
