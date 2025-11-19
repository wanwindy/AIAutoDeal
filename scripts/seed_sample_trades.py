"""
Seed sample orders and trades for leaderboard demo.

This script inserts a few Orders and Trades across different model_ids
within the last 72 hours so that /metrics/leaderboard returns data.

Usage:
  poetry run python scripts/seed_sample_trades.py

Environment overrides (optional):
  DATABASE_SYNC_DSN  SQLAlchemy sync DSN for the target DB
"""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta

from sqlalchemy import select

os.environ.setdefault(
    "DATABASE_SYNC_DSN",
    "postgresql+psycopg://postgres:123456@localhost:5432/aiautodeal",
)

from aiautodeal.db.session import get_session
from aiautodeal.models.trading import Account, Order, Trade


def get_or_create_account(name: str = "paper_default") -> Account:
    with get_session() as session:
        acc = session.scalar(select(Account).where(Account.name == name))
        if acc:
            return acc
        acc = Account(name=name, broker="paper", buying_power=100_000, equity=100_000, is_live=False)
        session.add(acc)
        session.flush()
        return acc


def seed_trades() -> None:
    now = datetime.utcnow()
    acc = get_or_create_account()

    # Restrict demo data to the two connected traders by default
    examples = [
        # model_id, side, price, qty, hours_ago
        ("DeepSeek Chat V3.1", "SELL", 150.0, 10.0, 4),
        ("Qwen3 Max", "BUY", 140.0, 5.0, 8),
    ]

    with get_session() as session:
        for model_id, side, price, qty, hours in examples:
            order = Order(
                id=uuid.uuid4(),
                account_id=acc.id,
                model_id=model_id,
                symbol="DEMO",
                side=side,
                order_type="MARKET",
                quantity=qty,
                status="FILLED",
                created_at=now - timedelta(hours=hours),
                updated_at=now - timedelta(hours=hours),
            )
            session.add(order)
            session.flush()

            trade = Trade(
                order_id=order.id,
                fill_price=price,
                fill_qty=qty,
                fee=0.0,
                exec_ts=now - timedelta(hours=hours - 1),
            )
            session.add(trade)

        print("Seeded sample orders and trades for leaderboard.")


if __name__ == "__main__":
    seed_trades()
