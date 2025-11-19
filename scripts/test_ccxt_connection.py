"""
CCXT 交易所连接测试脚本

测试各个交易所的连接和基本功能：
1. 账户信息查询
2. 持仓查询
3. 订单提交（市价单/限价单）
4. 订单取消
5. 支持的功能列表

使用方法：
    # 测试默认配置的交易所
    poetry run python scripts/test_ccxt_connection.py

    # 测试指定交易所
    poetry run python scripts/test_ccxt_connection.py --broker binance
    poetry run python scripts/test_ccxt_connection.py --broker okx

    # 列出所有支持的交易所
    poetry run python scripts/test_ccxt_connection.py --list-exchanges

    # 查看交易所支持的功能
    poetry run python scripts/test_ccxt_connection.py --check-caps binance
"""

import asyncio
import argparse
import logging
import sys
from pathlib import Path

from aiautodeal.adapters.broker.factory import (
    get_broker_client,
    list_supported_exchanges,
    check_exchange_capabilities,
)
from aiautodeal.adapters.broker.base import OrderSubmission
from aiautodeal.config import settings

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
# 同步写入到 docs/log.md，便于用户排查
try:
    log_path = Path(__file__).resolve().parents[1] / "docs" / "log.md"
    fh = logging.FileHandler(log_path, encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s"))
    logging.getLogger().addHandler(fh)
except Exception:
    pass
logger = logging.getLogger(__name__)


async def test_account_info(broker_type: str) -> None:
    """测试账户信息查询"""
    logger.info(f"\n{'='*60}")
    logger.info(f"测试 {broker_type} 账户信息查询")
    logger.info(f"{'='*60}")

    try:
        client = get_broker_client(broker_type)

        # 查询账户信息
        logger.info("正在获取账户信息...")
        account = await client.get_account(None)
        logger.info(f"��� 账户信息获取成功:")
        for key, value in account.items():
            logger.info(f"  {key}: {value}")

        # 确保正确关闭连接
        await client.close()
        logger.info(f"✅ {broker_type} 连接已正确关闭")

    except Exception as e:
        logger.error(f"❌ 账户信息查询失败: {e}")
        # 尝试确保连接关闭
        try:
            if 'client' in locals():
                await client.close()
        except Exception as close_error:
            logger.warning(f"关闭连接时出错: {close_error}")
        raise


async def test_positions(broker_type: str) -> None:
    """测试持仓查询"""
    logger.info(f"\n{'='*60}")
    logger.info(f"测试 {broker_type} 持仓查询")
    logger.info(f"{'='*60}")

    try:
        client = get_broker_client(broker_type)

        # 查询持仓
        positions = await client.get_positions(None)
        logger.info(f"✅ 持仓查询成功，共 {len(positions)} 个持仓:")

        if positions:
            for i, pos in enumerate(positions[:5], 1):  # 只显示前5个
                logger.info(f"\n  持仓 {i}:")
                for key, value in pos.items():
                    logger.info(f"    {key}: {value}")
        else:
            logger.info("  当前无持仓")

        await client.close()

    except Exception as e:
        logger.error(f"❌ 持仓查询失败: {e}")
        raise


async def test_order_submission(broker_type: str, dry_run: bool = True) -> None:
    """
    测试订单提交

    Args:
        broker_type: 券商类型
        dry_run: 是否模拟提交（不实际下单）
    """
    logger.info(f"\n{'='*60}")
    logger.info(f"测试 {broker_type} 订单提交 {'(模拟)' if dry_run else '(真实)'}")
    logger.info(f"{'='*60}")

    if not dry_run:
        logger.warning("⚠️  警告：将提交真实订单！")
        confirm = input("确认继续？(yes/no): ")
        if confirm.lower() != "yes":
            logger.info("已取消订单提交测试")
            return

    try:
        client = get_broker_client(broker_type)

        # 构建测试订单（小额市价单）
        order = OrderSubmission(
            symbol="BTC/USDT" if broker_type != "alpaca" else "AAPL",
            side="BUY",
            quantity=0.001 if broker_type != "alpaca" else 1,  # 加密货币用小额，股票用1股
            order_type="market",
        )

        if dry_run:
            logger.info(f"✅ 订单验证通过（未实际提交）:")
            logger.info(f"  交易对: {order.symbol}")
            logger.info(f"  方向: {order.side}")
            logger.info(f"  数量: {order.quantity}")
            logger.info(f"  类型: {order.order_type}")
        else:
            # 实际提交订单
            order_state = await client.submit_order(None, order)
            logger.info(f"✅ 订单提交成功:")
            logger.info(f"  订单ID: {order_state.broker_order_id}")
            logger.info(f"  状态: {order_state.status}")
            logger.info(f"  成交数量: {order_state.filled_qty}")

            # 如果是测试，尝试取消订单
            if order_state.status in ["PENDING", "NEW", "OPEN"]:
                logger.info(f"\n  尝试取消订单 {order_state.broker_order_id}...")
                await asyncio.sleep(1)  # 等待订单进入系统
                await client.cancel_order(None, order_state.broker_order_id)
                logger.info("  ✅ 订单取消成功")

        await client.close()

    except Exception as e:
        logger.error(f"❌ 订单提交测试失败: {e}")
        if "insufficient" in str(e).lower():
            logger.warning("提示：余额不足，请检查账户资金")
        raise


def test_list_exchanges() -> None:
    """列出所有支持的交易所"""
    logger.info(f"\n{'='*60}")
    logger.info("CCXT 支持的交易所列表")
    logger.info(f"{'='*60}\n")

    exchanges = list_supported_exchanges()

    if not exchanges:
        logger.error("❌ 无法获取交易所列表，请确认 CCXT 已安装")
        logger.info("\n安装命令: poetry add ccxt")
        return

    logger.info(f"✅ CCXT 支持 {len(exchanges)} 家交易所\n")

    # 分类显示
    major_exchanges = ["binance", "okx", "bybit", "huobi", "gateio", "kraken", "coinbase", "kucoin"]
    logger.info("主流交易所:")
    for ex in major_exchanges:
        if ex in exchanges:
            logger.info(f"  ✓ {ex}")

    logger.info(f"\n其他交易所 ({len(exchanges) - len(major_exchanges)} 家):")
    other = [ex for ex in exchanges if ex not in major_exchanges]
    for i in range(0, len(other), 5):
        logger.info(f"  {', '.join(other[i:i+5])}")

    logger.info("\n使用方法:")
    logger.info("  1. 在 .env 中配置: BROKER_TYPE=ccxt_generic")
    logger.info("  2. 设置交易所 ID: BROKER_CCXT_EXCHANGE_ID=kraken")
    logger.info("  3. 配置 API 密钥: BROKER_CCXT_API_KEY=...")


def test_exchange_capabilities(exchange_id: str) -> None:
    """检查交易所支持的功能"""
    logger.info(f"\n{'='*60}")
    logger.info(f"{exchange_id} 交易所功能支持")
    logger.info(f"{'='*60}\n")

    caps = check_exchange_capabilities(exchange_id)

    if not caps:
        logger.error(f"❌ 无法获取 {exchange_id} 的功能信息")
        logger.info(f"请检查交易所 ID 是否正确，可用的 ID 列表：")
        logger.info(f"  poetry run python scripts/test_ccxt_connection.py --list-exchanges")
        return

    logger.info("功能支持情况:\n")

    # 市场数据
    logger.info("市场数据:")
    logger.info(f"  获取行情: {'✅' if caps['fetchTicker'] else '❌'}")
    logger.info(f"  获取订单簿: {'✅' if caps['fetchOrderBook'] else '❌'}")
    logger.info(f"  获取成交记录: {'✅' if caps['fetchTrades'] else '❌'}")
    logger.info(f"  获取K线数据: {'✅' if caps['fetchOHLCV'] else '❌'}")

    # 交易功能
    logger.info("\n交易功能:")
    logger.info(f"  下单: {'✅' if caps['createOrder'] else '❌'}")
    logger.info(f"  撤单: {'✅' if caps['cancelOrder'] else '❌'}")
    logger.info(f"  查询订单: {'✅' if caps['fetchOrder'] else '❌'}")
    logger.info(f"  查询活动订单: {'✅' if caps['fetchOpenOrders'] else '❌'}")
    logger.info(f"  查询历史订单: {'✅' if caps['fetchClosedOrders'] else '❌'}")

    # 账户功能
    logger.info("\n账户功能:")
    logger.info(f"  查询余额: {'✅' if caps['fetchBalance'] else '❌'}")
    logger.info(f"  查询成交历史: {'✅' if caps['fetchMyTrades'] else '❌'}")
    logger.info(f"  查询持仓(期货): {'✅' if caps['fetchPositions'] else '❌'}")

    if caps['fetchPositions']:
        logger.info("\n✅ 此交易所支持期货/合约交易")


async def run_full_test(broker_type: str, real_order: bool = False) -> None:
    """运行完整测试套件"""
    logger.info(f"\n{'#'*60}")
    logger.info(f"#  开始测试 {broker_type.upper()} 交易所集成")
    logger.info(f"{'#'*60}\n")

    try:
        # 1. 测试账户信息
        await test_account_info(broker_type)

        # 2. 测试持仓查询
        await test_positions(broker_type)

        # 3. 测试订单提交（模拟/真实，取决于参数）
        await test_order_submission(broker_type, dry_run=not real_order)

        logger.info(f"\n{'#'*60}")
        logger.info(f"#  ✅ {broker_type.upper()} 所有测试通过！")
        logger.info(f"{'#'*60}\n")

    except Exception as e:
        logger.error(f"\n{'#'*60}")
        logger.error(f"#  ❌ {broker_type.upper()} 测试失败")
        logger.error(f"#  错误: {e}")
        logger.error(f"{'#'*60}\n")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="CCXT 交易所连接测试工具")
    parser.add_argument(
        "--broker",
        type=str,
        help="指定测试的券商类型（默认从配置文件读取）",
        choices=[
            "alpaca",
            "binance",
            "binance_futures",
            "okx",
            "bybit",
            "gateio",
            "huobi",
            "ccxt_generic",
        ],
    )
    parser.add_argument("--list-exchanges", action="store_true", help="列出所有支持的交易所")
    parser.add_argument("--check-caps", type=str, help="查看指定交易所支持的功能")
    parser.add_argument("--real-order", action="store_true", help="提交真实订单（危险！）")
    parser.add_argument("--timeout", type=int, default=60, help="设置请求超时时间（秒）")

    args = parser.parse_args()

    # 列出交易所
    if args.list_exchanges:
        test_list_exchanges()
        return

    # 查看交易所功能
    if args.check_caps:
        test_exchange_capabilities(args.check_caps)
        return

    # 运行测试
    broker_type = args.broker or settings.brokers.broker_type

    logger.info(f"当前配置: BROKER_TYPE={broker_type}")
    logger.info(f"超时设置: {args.timeout}秒")

    if args.real_order:
        logger.warning("\n⚠️⚠️⚠️  警告：将提交真实订单，可能产生实际费用！")
        logger.warning("建议先使用测试网：BROKER_XXX_TESTNET=True\n")

    # 特别处理OKX模拟盘
    if broker_type == "okx" and getattr(settings.brokers, 'okx_testnet', False):
        logger.info("ℹ️  OKX模拟盘模式已启用")
        logger.info("🔐 OKX 需要 Passphrase（BROKER_OKX_PASSWORD），即使在模拟盘")
        logger.info("💡 如果仍有问题，请检查 OKX 模拟盘 API Key/Secret/Passphrase 是否正确")

    asyncio.run(run_full_test(broker_type, real_order=args.real_order))


if __name__ == "__main__":
    main()
