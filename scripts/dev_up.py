"""
Developer convenience script to spin up the full demo stack:
- Ensures Postgres is running via docker compose (optional).
- Bootstraps the database schema and demo data (optional).
- Starts the FastAPI backend (reload enabled).
- Starts the Next.js frontend dev server.

Usage:
  poetry run python scripts/dev_up.py [--skip-docker] [--skip-bootstrap] [--no-backend] [--no-frontend]

The script blocks until interrupted (Ctrl+C) and will tear down child processes.
"""

from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Iterable
import shutil

ROOT_DIR = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT_DIR / "web"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Bring up the AIAutoDeal dev environment.")
    parser.add_argument("--skip-docker", action="store_true", help="Do not run docker compose (assume Postgres is up).")
    parser.add_argument("--skip-bootstrap", action="store_true", help="Skip database bootstrap and seeding.")
    parser.add_argument("--no-backend", action="store_true", help="Do not start the FastAPI dev server.")
    parser.add_argument("--no-frontend", action="store_true", help="Do not start the Next.js dev server.")
    return parser.parse_args()


def run(cmd: list[str], cwd: Path | None = None, env: dict[str, str] | None = None) -> None:
    pretty = " ".join(cmd)
    print(f"[dev-up] -> {pretty}")
    subprocess.run(cmd, cwd=cwd, env=env, check=True)


def docker_compose_up() -> None:
    commands = [
        ["docker", "compose", "up", "-d", "postgres"],
        ["docker-compose", "up", "-d", "postgres"],
    ]
    for cmd in commands:
        try:
            run(cmd, cwd=ROOT_DIR)
            print("[dev-up] OK Postgres container ensured via docker compose.")
            return
        except FileNotFoundError:
            continue
        except subprocess.CalledProcessError as exc:
            print(f"[dev-up] WARN docker compose command failed ({exc}). Continuing...")
            return
    print("[dev-up] WARN docker compose not found; assuming Postgres is already running.")


def ensure_node_modules() -> None:
    if shutil.which("npm") is None:
        print("[dev-up] WARN npm command not found; skipping frontend dependency installation.")
        return
    if (WEB_DIR / "node_modules").exists():
        return
    print("[dev-up] Installing npm dependencies (first run)...")
    run(["npm", "install"], cwd=WEB_DIR)


def bootstrap_database() -> None:
    env = os.environ.copy()
    env.setdefault("PYTHONUNBUFFERED", "1")
    run([sys.executable, "-m", "scripts.bootstrap_db"], cwd=ROOT_DIR, env=env)
    run([sys.executable, "scripts/seed_sample_trades.py"], cwd=ROOT_DIR, env=env)
    run([sys.executable, "scripts/seed_sample_ai_logs.py"], cwd=ROOT_DIR, env=env)


def start_backend() -> subprocess.Popen[bytes]:
    env = os.environ.copy()
    env.setdefault("PYTHONUNBUFFERED", "1")
    return subprocess.Popen(
        [sys.executable, "scripts/run_api.py", "--host", "0.0.0.0", "--port", "8080"],
        cwd=ROOT_DIR,
        env=env,
    )


def start_frontend() -> subprocess.Popen[bytes]:
    if shutil.which("npm") is None:
        print("[dev-up] WARN npm command not found; frontend dev server will not be started.")
        return None
    env = os.environ.copy()
    env.setdefault("FORCE_COLOR", "1")
    try:
        return subprocess.Popen(["npm", "run", "dev"], cwd=WEB_DIR, env=env)
    except FileNotFoundError:
        # Defensive: in some Windows/PATH configurations shutil.which('npm') may succeed
        # but CreateProcess still fails. Fall back to a friendly message and continue.
        print(
            "[dev-up] ERROR unable to start frontend: 'npm' not found at runtime.\n"
            "         Please install Node.js (https://nodejs.org) and ensure 'npm' is in PATH,\n"
            "         or run with --no-frontend to skip starting the web app."
        )
        return None


def terminate_processes(processes: Iterable[subprocess.Popen[bytes]]) -> None:
    procs = [proc for proc in processes if proc]
    if not procs:
        return
    print("\n[dev-up] Shutting down child processes...")
    for proc in procs:
        if proc.poll() is None:
            proc.terminate()
    time.sleep(1.0)
    for proc in procs:
        if proc.poll() is None:
            proc.kill()


def main() -> None:
    args = parse_args()
    print("[dev-up] Starting AIAutoDeal dev environment")
    if not args.skip_docker:
        docker_compose_up()
    if not args.skip_bootstrap:
        bootstrap_database()
    ensure_node_modules()

    backend = start_backend() if not args.no_backend else None
    if backend:
        time.sleep(2.0)
    frontend = start_frontend() if not args.no_frontend else None

    if backend:
        print("[dev-up] OK Backend running on http://localhost:8080")
    if frontend:
        print("[dev-up] OK Frontend running on http://localhost:3000")
    if backend or frontend:
        print("[dev-up] Press Ctrl+C to stop active processes.")
    else:
        print("[dev-up] No long-running processes were started (nothing to wait for).")
        return

    def _handle_interrupt(signum: int, frame) -> None:  # type: ignore[override]
        terminate_processes(proc for proc in (frontend, backend) if proc)

    signal.signal(signal.SIGINT, _handle_interrupt)
    signal.signal(signal.SIGTERM, _handle_interrupt)

    wait_target = backend or frontend
    try:
        if wait_target:
            wait_target.wait()
    finally:
        terminate_processes(proc for proc in (frontend, backend) if proc)


if __name__ == "__main__":
    main()
