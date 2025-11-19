#!/usr/bin/env python3
"""
Create a dated snapshot of docs/PROGRESS.md under docs/history/.

Usage:
    python scripts/roll_progress_snapshot.py
"""

from __future__ import annotations

import os
import shutil
from datetime import datetime

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO_ROOT, "docs", "PROGRESS.md")
DEST_DIR = os.path.join(REPO_ROOT, "docs", "history")


def main() -> None:
    os.makedirs(DEST_DIR, exist_ok=True)
    date = datetime.now().strftime("%Y-%m-%d")
    dest = os.path.join(DEST_DIR, f"PROGRESS_{date}.md")
    shutil.copy2(SRC, dest)
    print(f"[roll_progress_snapshot] wrote {os.path.relpath(dest, REPO_ROOT)}")


if __name__ == "__main__":
    main()

