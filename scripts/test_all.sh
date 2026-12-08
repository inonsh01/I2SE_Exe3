#!/usr/bin/env bash
# Run the same suites as CI: pytest on CPython, then the shared core on MicroPython.
set -euo pipefail
cd "$(dirname "$0")/.."

# Use the project venv if it exists (override with PYTHON=...).
if [ -z "${PYTHON:-}" ] && [ -x .venv/bin/python ]; then PYTHON=.venv/bin/python; fi

echo "== pytest (CPython) =="
"${PYTHON:-python3}" -m pytest -q

echo "== shared core (MicroPython) =="
if ! command -v micropython >/dev/null 2>&1; then
  echo "micropython not found. Install it: brew install micropython (macOS) or sudo apt-get install micropython (Ubuntu)." >&2
  exit 1
fi
micropython tests/mpy_runner.py

echo "== shared vectors (MicroPython) =="
micropython tests/vectors/run_vectors.py
