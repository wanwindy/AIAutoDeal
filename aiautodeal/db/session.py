"""
Database session factories for sync and async SQLAlchemy usage.
"""

from __future__ import annotations

from contextlib import asynccontextmanager, contextmanager
from typing import AsyncIterator, Iterator

from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session, sessionmaker

from aiautodeal.config import settings
from aiautodeal.db.base import Base


sync_engine = create_engine(settings.db.sync_dsn, echo=settings.db.echo, future=True)
try:
    async_engine = create_async_engine(settings.db.async_dsn, echo=settings.db.echo, future=True)
    AsyncSessionLocal = async_sessionmaker(bind=async_engine, expire_on_commit=False, class_=AsyncSession)
except ModuleNotFoundError:
    async_engine = None
    AsyncSessionLocal = None

SyncSessionLocal = sessionmaker(bind=sync_engine, expire_on_commit=False, class_=Session)


def create_all() -> None:
    """
    Create database tables using the declarative Base metadata.
    Intended for local development bootstrap.
    """
    Base.metadata.create_all(bind=sync_engine)


@contextmanager
def get_session() -> Iterator[Session]:
    session: Session = SyncSessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@asynccontextmanager
async def get_async_session() -> AsyncIterator[AsyncSession]:
    if AsyncSessionLocal is None:
        raise RuntimeError("Async database session is unavailable (asyncpg not installed)")
    session: AsyncSession = AsyncSessionLocal()
    try:
        yield session
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    finally:
        await session.close()
