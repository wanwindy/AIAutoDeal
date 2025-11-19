"""
Utility script to ensure the Postgres database exists and migrate ORM tables.

Environment variables:
    DATABASE_ADMIN_DSN  Admin DSN with rights to create databases.
    DATABASE_NAME       Target database name (default: aiautodeal).
    DATABASE_SYNC_DSN   SQLAlchemy sync DSN pointing at the target DB.
"""

from __future__ import annotations

import os

from sqlalchemy import create_engine, text

from aiautodeal.db.base import Base  # noqa: F401 ensures models register metadata
from aiautodeal.models import trading  # noqa: F401


def main() -> None:
    admin_dsn = os.getenv(
        "DATABASE_ADMIN_DSN",
        # Default admin DSN; adjust if your local Postgres uses different creds
        "postgresql+psycopg://postgres:123456@localhost:5432/postgres",
    )
    database_name = os.getenv("DATABASE_NAME", "aiautodeal")
    # 直接使用postgres用户，不创建新用户
    app_user = "postgres"
    app_password = "123456"
    target_dsn = os.getenv(
        "DATABASE_SYNC_DSN",
        # Use the application user for creating tables when possible
        f"postgresql+psycopg://{app_user}:{app_password}@localhost:5432/{database_name}",
    )

    admin_engine = create_engine(admin_dsn, isolation_level="AUTOCOMMIT", future=True)
    with admin_engine.connect() as conn:
        # 1) Ensure database exists
        exists = conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :name"),
            {"name": database_name},
        ).scalar()
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{database_name}"'))

    target_engine = create_engine(target_dsn, future=True)
    Base.metadata.create_all(target_engine)
    target_engine.dispose()
    admin_engine.dispose()


if __name__ == "__main__":
    main()
