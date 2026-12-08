#!/usr/bin/env bash
# Run the same suites as CI: pytest on CPython, then the shared core on MicroPython.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== pytest (CPython) =="
python3 -m pytest -q

echo "== shared core (MicroPython) =="
if ! command -v micropython >/dev/null 2>&1; then
  echo "micropython not found. Install it: brew install micropython (macOS) or sudo apt-get install micropython (Ubuntu)." >&2
  exit 1
fi
micropython tests/mpy_runner.py
