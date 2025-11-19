"""
Seed database with a sample paper trading account.
"""

from __future__ import annotations

import os

from sqlalchemy.exc import IntegrityError

os.environ.setdefault(
    "DATABASE_SYNC_DSN",
    "postgresql+psycopg://postgres:123456@localhost:5432/aiautodeal",
)
os.environ.setdefault(
    "DATABASE_ASYNC_DSN",
    "postgresql+asyncpg://postgres:123456@localhost:5432/aiautodeal",
)

from aiautodeal.services import AccountCreate, create_account


def main() -> None:
    try:
        account = create_account(
            AccountCreate(
                name="paper_default",
                broker="paper",
                buying_power=100_000,
                equity=100_000,
                is_live=False,
            )
        )
        print(f"Created account {account.name} ({account.id})")
    except IntegrityError:
        print("Account 'paper_default' already exists.")


if __name__ == "__main__":
    main()
