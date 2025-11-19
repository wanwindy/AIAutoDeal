"""
Seed demo AI trader logs so that /ai/logs returns structured content.

Usage:
  poetry run python scripts/seed_sample_ai_logs.py
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta

from sqlalchemy import select

os.environ.setdefault(
    "DATABASE_SYNC_DSN",
    "postgresql+psycopg://postgres:123456@localhost:5432/aiautodeal",
)

from aiautodeal.db.session import get_session
from aiautodeal.models import AITraderLog, Account


def get_or_create_account(name: str = "paper_default") -> Account:
    with get_session() as session:
        account = session.scalar(select(Account).where(Account.name == name))
        if account:
            return account
        account = Account(
            name=name,
            broker="paper",
            buying_power=100_000,
            equity=100_000,
            is_live=False,
        )
        session.add(account)
        session.flush()
        return account


def seed_logs() -> None:
    account = get_or_create_account()
    now = datetime.utcnow()

    sample_events = [
        {
            "action": "PROMPT",
            "minutes_ago": 45,
            "symbol": "BTC/USDT",
            "message": "Dispatching LLM prompt with market snapshot",
            "payload": {
                "symbols": ["BTC/USDT", "ETH/USDT"],
                "summary": {"equity": 102432.18, "cash": 82432.18},
            },
        },
        {
            "action": "DECISION",
            "minutes_ago": 43,
            "symbol": "BTC/USDT",
            "message": "LLM proposed long BTC position",
            "payload": {"confidence": 0.74, "target_notional": 5000},
        },
        {
            "action": "RISK",
            "minutes_ago": 42,
            "symbol": "BTC/USDT",
            "message": "Risk engine approved decision",
            "payload": {"checks": ["max_position", "drawdown"], "verdict": "PASS"},
        },
        {
            "action": "EXECUTION",
            "minutes_ago": 41,
            "symbol": "BTC/USDT",
            "message": "Submitted market order via PaperBroker",
            "payload": {"quantity": 0.12, "broker_order_id": "DEMO-123"},
        },
        {
            "action": "FILL",
            "minutes_ago": 40,
            "symbol": "BTC/USDT",
            "message": "Order filled at execution venue",
            "payload": {"fill_price": 68231.5, "fill_qty": 0.12},
        },
        {
            "action": "PROMPT",
            "minutes_ago": 25,
            "symbol": "ETH/USDT",
            "message": "Dispatching LLM prompt with market snapshot",
            "payload": {
                "symbols": ["ETH/USDT", "SOL/USDT"],
                "summary": {"equity": 103812.67, "cash": 81012.67},
            },
        },
        {
            "action": "DECISION",
            "minutes_ago": 23,
            "symbol": "ETH/USDT",
            "message": "LLM proposed hold stance",
            "payload": {"confidence": 0.42, "reason": "Momentum fading"},
        },
        {
            "action": "RISK",
            "minutes_ago": 22,
            "symbol": "ETH/USDT",
            "message": "Risk engine requested cooldown",
            "payload": {"checks": ["cooldown"], "verdict": "DENY"},
        },
    ]

    with get_session() as session:
        for entry in sample_events:
            log = AITraderLog(
                trader_id="momentum_v1",
                model_id="DeepSeek Chat V3.1",
                account_id=account.id,
                symbol=entry["symbol"],
                action=entry["action"],
                message=entry["message"],
                payload=entry["payload"],
                created_at=now - timedelta(minutes=entry["minutes_ago"]),
            )
            session.add(log)
        print("Seeded demo AI trader logs.")


if __name__ == "__main__":
    seed_logs()

