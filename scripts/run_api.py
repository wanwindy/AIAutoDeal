"""
Developer entrypoint to run the FastAPI server.
"""

from __future__ import annotations

import argparse
import logging
import os
import uvicorn

from aiautodeal.config import settings


def main() -> None:
    parser = argparse.ArgumentParser(description="Run AIAutoDeal FastAPI server")
    parser.add_argument("--host", default=settings.api_host, help="Host to bind (default from settings)")
    parser.add_argument("--port", type=int, default=settings.api_port, help="Port to bind (default from settings)")
    parser.add_argument("--log-level", default=os.getenv("LOG_LEVEL", "INFO"), help="Logging level (DEBUG, INFO, WARNING)")
    args = parser.parse_args()

    # Configure root logging to see app logs (RiskEngine/Orchestrator etc.)
    logging.basicConfig(level=getattr(logging, str(args.log_level).upper(), logging.INFO))

    # Use factory import string to enable reload
    uvicorn.run(
        "aiautodeal.api.main:create_app",
        host=args.host,
        port=args.port,
        reload=True,
        factory=True,
        log_level=str(args.log_level).lower(),
    )


if __name__ == "__main__":
    main()
