"""
Account and portfolio service helpers.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Iterable

from pydantic import BaseModel, Field

from aiautodeal.db.session import get_session
from aiautodeal.models import Account, Order, Position


class AccountCreate(BaseModel):
    name: str = Field(..., max_length=64)
    broker: str = Field(..., max_length=32)
    buying_power: float = 0.0
    equity: float = 0.0
    is_live: bool = False


class AccountOut(BaseModel):
    id: uuid.UUID
    name: str
    broker: str
    buying_power: float
    equity: float
    is_live: bool

    class Config:
        from_attributes = True


class PositionOut(BaseModel):
    symbol: str
    quantity: float
    average_price: float
    unrealized_pnl: float

    class Config:
        from_attributes = True


class OrderOut(BaseModel):
    id: uuid.UUID
    model_id: str
    symbol: str
    side: str
    quantity: float
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


def create_account(payload: AccountCreate) -> AccountOut:
    with get_session() as session:
        account = Account(
            name=payload.name,
            broker=payload.broker,
            buying_power=payload.buying_power,
            equity=payload.equity,
            is_live=payload.is_live,
        )
        session.add(account)
        session.flush()
        return AccountOut.model_validate(account)


def list_accounts() -> Iterable[AccountOut]:
    with get_session() as session:
        accounts = session.query(Account).order_by(Account.created_at.desc()).all()
        return [AccountOut.model_validate(acc) for acc in accounts]


def get_account(account_id: uuid.UUID) -> AccountOut | None:
    with get_session() as session:
        account = session.get(Account, account_id)
        return AccountOut.model_validate(account) if account else None


def list_positions(account_id: uuid.UUID) -> list[PositionOut]:
    with get_session() as session:
        rows = session.query(Position).filter(Position.account_id == account_id).all()
        return [PositionOut.model_validate(row) for row in rows]


def list_orders(account_id: uuid.UUID) -> list[OrderOut]:
    with get_session() as session:
        rows = (
            session.query(Order)
            .filter(Order.account_id == account_id)
            .order_by(Order.created_at.desc())
            .all()
        )
        return [OrderOut.model_validate(row) for row in rows]
