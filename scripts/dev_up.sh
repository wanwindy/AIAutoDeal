#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

if ! command -v poetry >/dev/null 2>&1; then
  echo "[dev-up] poetry is required but not found in PATH." >&2
  exit 1
fi

poetry run python "$PROJECT_ROOT/scripts/dev_up.py" "$@"
