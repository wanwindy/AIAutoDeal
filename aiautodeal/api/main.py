"""
FastAPI application factory wiring routes and dependencies.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from aiautodeal.api.routes import accounts, ai, intents, metrics
from aiautodeal.api.routes import market as market_routes
from aiautodeal.config import settings
from aiautodeal.traders import AITraderEngine

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    app = FastAPI(title="AIAutoDeal", version="0.1.0")
    trader_engine = AITraderEngine()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(accounts.router, prefix="/accounts", tags=["accounts"])
    app.include_router(intents.router, prefix="/intents", tags=["intents"])
    app.include_router(metrics.router, prefix="/metrics", tags=["metrics"])
    app.include_router(ai.router, prefix="/ai", tags=["ai"])
    app.include_router(market_routes.router, prefix="/market", tags=["market"])

    @app.get("/healthz")
    async def healthcheck() -> dict[str, str]:
        logger.debug("Health check invoked")
        return {"status": "ok", "environment": settings.environment}

    @app.on_event("startup")
    async def start_traders() -> None:
        await trader_engine.start()

    @app.on_event("shutdown")
    async def stop_traders() -> None:
        await trader_engine.stop()

    return app
