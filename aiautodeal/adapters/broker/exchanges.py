"""
OKX 交易所适配器

支持 OKX 现货、合约、期权交易
"""

from __future__ import annotations

import logging

from aiautodeal.adapters.broker.ccxt_base import CCXTClient
from aiautodeal.config import settings

logger = logging.getLogger(__name__)


class OKXClient(CCXTClient):
    """
    OKX 交易所客户端

    支持功能：
    - 现货交易
    - 永续合约
    - 交割合约
    - 期权交易
    - 统一账户模式
    """

    def __init__(
        self,
        api_key: str | None = None,
        api_secret: str | None = None,
        password: str | None = None,
        testnet: bool = False,
        market_type: str = "spot",
    ) -> None:
        """
        初始化 OKX 客户端

        Args:
            api_key: API Key
            api_secret: API Secret
            password: API Passphrase（OKX 必需）
            testnet: 是否使用测试网
            market_type: 市场类型（spot, swap, futures, option）
        """
        # 从配置文件读取凭证
        api_key = api_key or settings.brokers.okx_api_key
        api_secret = api_secret or settings.brokers.okx_secret_key
        password = password or settings.brokers.okx_password

        if not api_key or not api_secret or not password:
            raise ValueError(
                "OKX requires api_key, secret, and passphrase (password) even on testnet. "
                "Please set BROKER_OKX_API_KEY, BROKER_OKX_SECRET_KEY, and BROKER_OKX_PASSWORD in .env."
            )

        # OKX 特定选项（规范化 market_type）
        market_type_norm = (market_type or "spot").lower()
        if market_type_norm == "futures":
            market_type_norm = "future"
        if market_type_norm in {"perp", "perpetual"}:
            market_type_norm = "swap"

        options = {
            "defaultType": market_type_norm,  # spot, swap, future, option
        }

        super().__init__(
            exchange_id="okx",
            api_key=api_key,
            api_secret=api_secret,
            password=password,
            testnet=testnet,
            options=options,
        )

        self.market_type = market_type_norm
        logger.info(f"OKX client initialized, market_type={market_type_norm}, testnet={testnet}")


class BybitClient(CCXTClient):
    """
    Bybit 交易所客户端

    支持功能：
    - 现货交易
    - 线性合约（USDT）
    - 反向合约（Inverse）
    - 统一交易账户
    """

    def __init__(
        self,
        api_key: str | None = None,
        api_secret: str | None = None,
        testnet: bool = False,
        market_type: str = "spot",
    ) -> None:
        """
        初始化 Bybit 客户端

        Args:
            api_key: API Key
            api_secret: API Secret
            testnet: 是否使用测试网
            market_type: 市场类型（spot, linear, inverse）
        """
        # 从配置文件读取凭证
        api_key = api_key or settings.brokers.bybit_api_key
        api_secret = api_secret or settings.brokers.bybit_secret_key

        if not api_key or not api_secret:
            raise ValueError("Bybit API credentials are required")

        # Bybit 特定选项
        options = {
            "defaultType": market_type,  # spot, linear, inverse
        }

        super().__init__(
            exchange_id="bybit",
            api_key=api_key,
            api_secret=api_secret,
            testnet=testnet,
            options=options,
        )

        self.market_type = market_type
        logger.info(f"Bybit client initialized, market_type={market_type}, testnet={testnet}")


class GateioClient(CCXTClient):
    """
    Gate.io 交易所客户端

    支持功能：
    - 现货交易
    - 永续合约
    - 交割合约
    - 期权
    """

    def __init__(
        self,
        api_key: str | None = None,
        api_secret: str | None = None,
        testnet: bool = False,
        market_type: str = "spot",
    ) -> None:
        """
        初始化 Gate.io 客户端

        Args:
            api_key: API Key
            api_secret: API Secret
            testnet: 是否使用测试网
            market_type: 市场类型（spot, swap, futures）
        """
        # 从配置文件读取凭证
        api_key = api_key or settings.brokers.gateio_api_key
        api_secret = api_secret or settings.brokers.gateio_secret_key

        if not api_key or not api_secret:
            raise ValueError("Gate.io API credentials are required")

        options = {
            "defaultType": market_type,
        }

        super().__init__(
            exchange_id="gateio",
            api_key=api_key,
            api_secret=api_secret,
            testnet=testnet,
            options=options,
        )

        self.market_type = market_type
        logger.info(f"Gate.io client initialized, market_type={market_type}, testnet={testnet}")


class HuobiClient(CCXTClient):
    """
    Huobi (HTX) 交易所客户端

    支持功能：
    - 现货交易
    - 线性合约
    - 反向合约
    """

    def __init__(
        self,
        api_key: str | None = None,
        api_secret: str | None = None,
        testnet: bool = False,
        market_type: str = "spot",
    ) -> None:
        """
        初始化 Huobi 客户端

        Args:
            api_key: API Key
            api_secret: API Secret
            testnet: 是否使用测试网
            market_type: 市场类型（spot, linear, inverse）
        """
        # 从配置文件读取凭证
        api_key = api_key or settings.brokers.huobi_api_key
        api_secret = api_secret or settings.brokers.huobi_secret_key

        if not api_key or not api_secret:
            raise ValueError("Huobi API credentials are required")

        options = {
            "defaultType": market_type,
        }

        super().__init__(
            exchange_id="huobi",
            api_key=api_key,
            api_secret=api_secret,
            testnet=testnet,
            options=options,
        )

        self.market_type = market_type
        logger.info(f"Huobi client initialized, market_type={market_type}, testnet={testnet}")
