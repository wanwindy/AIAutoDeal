"""
In-memory broker adapter for development and testing with position tracking.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from aiautodeal.adapters.broker.base import BrokerClient, OrderState, OrderSubmission
from aiautodeal.models import Position, Trade
from aiautodeal.db.session import get_session


class PaperBrokerClient(BrokerClient):
    def __init__(self) -> None:
        self._orders: dict[str, dict[str, Any]] = {}
        # Simple mock price database
        self._mock_prices: dict[str, float] = {
            "AAPL": 175.0,
            "GOOGL": 140.0,
            "MSFT": 380.0,
            "TSLA": 250.0,
            "NVDA": 480.0,
            "BTC/USD": 43000.0,
            "ETH/USD": 2300.0,
        }

    async def submit_order(self, account_id: uuid.UUID, order: OrderSubmission) -> OrderState:
        broker_order_id = str(uuid.uuid4())

        # Get mock price
        price = self._mock_prices.get(order.symbol, 100.0)

        # Store order state
        self._orders[broker_order_id] = {
            "symbol": order.symbol,
            "side": order.side,
            "qty": order.quantity,
            "price": price,
            "status": "filled",
            "account_id": account_id,
        }

        # Update position in database
        self._update_position(account_id, order.symbol, order.side, order.quantity, price)

        # Create trade record
        order_id = uuid.uuid4()
        self._create_trade_record(order_id, broker_order_id, order.quantity, price)

        return OrderState(
            order_id=order_id,
            broker_order_id=broker_order_id,
            status="FILLED",
            filled_qty=float(order.quantity),
            avg_fill_price=price,
            raw=self._orders[broker_order_id],
        )

    def _update_position(
        self, account_id: uuid.UUID, symbol: str, side: str, qty: float, price: float
    ) -> None:
        """Update position in database based on order fill."""
        with get_session() as session:
            position = (
                session.query(Position)
                .filter(Position.account_id == account_id, Position.symbol == symbol)
                .one_or_none()
            )

            qty_delta = qty if side == "buy" else -qty

            if position:
                # Update existing position
                new_qty = position.quantity + qty_delta

                if new_qty == 0:
                    # Close position
                    session.delete(position)
                else:
                    # Calculate new average price
                    if (position.quantity > 0 and qty_delta > 0) or (position.quantity < 0 and qty_delta < 0):
                        # Adding to position - update average price
                        total_value = (position.quantity * position.average_price) + (qty_delta * price)
                        position.average_price = total_value / new_qty
                    # If reducing position, keep existing average price

                    position.quantity = new_qty
                    position.updated_at = datetime.utcnow()
            else:
                # Create new position
                if qty_delta != 0:
                    position = Position(
                        account_id=account_id,
                        symbol=symbol,
                        quantity=qty_delta,
                        average_price=price,
                        unrealized_pnl=0.0,
                    )
                    session.add(position)

            session.commit()

    def _create_trade_record(
        self, order_id: uuid.UUID, broker_order_id: str, qty: float, price: float
    ) -> None:
        """Create trade record for audit trail."""
        # Note: We need the Order record first, but orchestrator creates it
        # For now, we'll skip this as it requires the Order.id which is created after
        # In a real implementation, this would be called after Order persistence
        pass

    async def cancel_order(self, account_id: uuid.UUID, broker_order_id: str) -> None:
        if broker_order_id in self._orders:
            self._orders[broker_order_id]["status"] = "cancelled"

    async def get_positions(self, account_id: uuid.UUID) -> list[dict[str, Any]]:
        """Get positions from database."""
        with get_session() as session:
            positions = (
                session.query(Position)
                .filter(Position.account_id == account_id)
                .all()
            )
            return [
                {
                    "symbol": pos.symbol,
                    "qty": pos.quantity,
                    "avg_price": pos.average_price,
                    "unrealized_pnl": pos.unrealized_pnl,
                }
                for pos in positions
            ]

    async def get_account(self, account_id: uuid.UUID) -> dict[str, Any]:
        return {"equity": 100_000, "buying_power": 100_000}

    def get_mock_price(self, symbol: str) -> float:
        """Get mock price for a symbol."""
        return self._mock_prices.get(symbol, 100.0)

    def set_mock_price(self, symbol: str, price: float) -> None:
        """Set mock price for testing."""
        self._mock_prices[symbol] = price
