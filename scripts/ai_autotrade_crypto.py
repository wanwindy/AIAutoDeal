#!/usr/bin/env python3
"""
AI 自动交易（加密货币）基础闭环示例

功能：
- 使用集成的 NewAPI 客户端生成交易信号（LONG/SHORT/FLAT）
- 构造 SignalIntent，经风控评估通过后由执行编排器下单
- 券商客户端由配置决定（BROKER_TYPE=stub/binance/okx/.../ccxt_generic）

前置：
- 数据库已初始化，存在至少一个账户（可用 scripts/seed_sample_account.py）
- .env 已配置 AI_NEWAPI_API_KEY；如需真实交易所，配置对应 BROKER_* 与 CCXT 变量

运行：
    poetry run python scripts/ai_autotrade_crypto.py --symbol BTC/USDT --qty 0.001 
    poetry run python scripts/ai_autotrade_crypto.py --symbol ETH/USDT --qty 0.01 --model deepseek-chat

注意：
- 测试前建议使用测试网或 stub/paper，避免真实资金风险。
"""

from __future__ import annotations

import argparse
import asyncio
import uuid
from dataclasses import dataclass

from aiautodeal.adapters.ai import NewAPIClient, system_message, user_message
from aiautodeal.config import settings
from aiautodeal.db.session import get_session
from aiautodeal.events import SignalDirection, SignalIntent
from aiautodeal.models import Account
from aiautodeal.risk.engine import RiskDecisionResult
from aiautodeal.services.container import get_execution_orchestrator, get_risk_engine


@dataclass
class AISignal:
    direction: SignalDirection
    confidence: float
    reason: str


async def generate_ai_signal(symbol: str, model: str | None = None) -> AISignal:
    prompt = f"""
请基于以下条件为加密货币生成一个交易信号（严格按格式输出）：

标的: {symbol}
当前任务：在不掌握额外行情接口的前提下，给出方向判断及置信度（用于演示）。

输出格式（唯一一行）：
DIRECTION|CONFIDENCE|REASON

取值约定：
- DIRECTION: LONG（做多）或 SHORT（做空）或 FLAT（观望）
- CONFIDENCE: 0.0-1.0 浮点数（两位小数）
- REASON: 简短原因（<=50字）
""".strip()

    async with NewAPIClient() as client:
        resp = await client.chat(
            [system_message("你是量化交易助手，输出严格遵循格式。"), user_message(prompt)],
            model=model,
            temperature=0.2,
            max_tokens=120,
        )

    text = resp.content.strip()
    parts = [p.strip() for p in text.split("|")]
    if len(parts) >= 3:
        raw_dir = parts[0].upper()
        direction = (
            SignalDirection.LONG if raw_dir.startswith("LONG") else
            SignalDirection.SHORT if raw_dir.startswith("SHORT") else
            SignalDirection.FLAT
        )
        try:
            conf = float(parts[1])
        except Exception:
            conf = 0.5
        reason = parts[2]
    else:
        direction, conf, reason = SignalDirection.FLAT, 0.0, "格式不符"

    return AISignal(direction=direction, confidence=conf, reason=reason)


def pick_account() -> uuid.UUID:
    with get_session() as session:
        row = session.query(Account).order_by(Account.created_at.asc()).first()
        if not row:
            raise RuntimeError("No account found. Run scripts/bootstrap_db.py and scripts/seed_sample_account.py first.")
        return row.id  # type: ignore[return-value]


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--symbol", default="BTC/USDT", help="交易对，如 BTC/USDT（CCXT）或 BTC/USD（stub）")
    parser.add_argument("--qty", type=float, default=0.001, help="下单数量（正数）")
    parser.add_argument("--model", default=None, help="AI 模型名，默认使用配置")
    parser.add_argument("--account", default=None, help="账户 UUID，不传则自动选择首个账户")
    args = parser.parse_args()

    account_id = uuid.UUID(args.account) if args.account else pick_account()
    symbol = args.symbol

    print(f"Broker type: {settings.brokers.broker_type}")
    print(f"Using account: {account_id}")
    print(f"Generating AI signal for {symbol} ...")
    sig = await generate_ai_signal(symbol, model=args.model)
    print(f"AI => {sig.direction.value}|{sig.confidence:.2f}|{sig.reason}")

    if sig.direction == SignalDirection.FLAT:
        print("Skip placing order because direction is FLAT")
        return

    intent = SignalIntent(
        model_id=args.model or settings.ai.model_name,
        account_id=account_id,
        symbol=symbol,
        direction=sig.direction,
        target_quantity=abs(args.qty),
        max_slippage_bps=settings.execution.default_max_slippage_bps,
    )

    # 风控评估
    risk_engine = get_risk_engine()
    result: RiskDecisionResult = risk_engine.evaluate(intent)
    print(f"Risk => approved={result.approved} reason={result.reason}")
    if not result.approved:
        return

    # 执行下单
    orchestrator = get_execution_orchestrator()
    res = await orchestrator.process_intent(intent)
    if not res:
        print("Execution failed or skipped.")
        return
    print(f"Order => order_id={res.order_id} broker_order_id={res.broker_order_id} status={res.status}")


if __name__ == "__main__":
    asyncio.run(main())

