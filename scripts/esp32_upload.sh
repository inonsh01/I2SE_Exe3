#!/usr/bin/env bash
# Copy the shared core and the firmware to the ESP32, then reset it (008 research R6).
#
#   scripts/esp32_upload.sh [--dry-run] [--port DEVICE]
#
# Needs MicroPython already flashed on the board (README, one-time setup) and mpremote
# (pip install -e ".[esp32]"). --dry-run only lists the files. Without --port, mpremote finds the
# board on its own.
set -euo pipefail
cd "$(dirname "$0")/.."

dry_run=0
device=""
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) dry_run=1; shift ;;
    --port) [ $# -ge 2 ] || { echo "esp32_upload: --port needs a device" >&2; exit 2; }
            device="$2"; shift 2 ;;
    *) echo "usage: scripts/esp32_upload.sh [--dry-run] [--port DEVICE]" >&2; exit 2 ;;
  esac
done

# Source file and its place on the board. local.py, tests and caches are not copied.
pairs=()
for f in src/elevator_core/*.py; do pairs+=("$f" ":elevator_core/$(basename "$f")"); done
for f in settings server board main; do pairs+=("firmware/esp32/$f.py" ":$f.py"); done

if [ "$dry_run" = 1 ]; then
  for ((i = 0; i < ${#pairs[@]}; i += 2)); do echo "${pairs[i]} -> ${pairs[i+1]}"; done
  exit 0
fi

if ! command -v mpremote >/dev/null 2>&1; then
  echo "esp32_upload: mpremote not found. Install it: pip install -e \".[esp32]\"" >&2
  exit 1
fi

args=()
[ -n "$device" ] && args+=(connect "$device")
args+=(exec "import os
try:
    os.mkdir('elevator_core')
except OSError:
    pass")
for ((i = 0; i < ${#pairs[@]}; i += 2)); do args+=(+ fs cp "${pairs[i]}" "${pairs[i+1]}"); done
args+=(+ reset)

echo "uploading $(( ${#pairs[@]} / 2 )) files..."
if ! mpremote "${args[@]}"; then
  echo "esp32_upload: upload failed. Is the board connected over USB, and is no other program using its port?" >&2
  exit 1
fi
echo "done: the board restarts and opens Elevator-ESP32. Log: mpremote${device:+ connect $device} repl"
