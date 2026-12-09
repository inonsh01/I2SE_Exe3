# tests/hardware

`run_checks.py` runs the automated ESP32 hardware checks 3, 4, 5 and 8
([hardware checklist](../../docs/testing/hardware-checklist.md), T5, D23). It needs a board, or
the firmware running on the PC:

```bash
python tests/hardware/run_checks.py --host 192.168.4.1               # the real board
micropython firmware/esp32/local.py --port 5055                       # or the firmware on the PC
python tests/hardware/run_checks.py --host 127.0.0.1 --port 5055
```

Reports and run files go to `tests/hardware/reports/` (ignored by git). Copy the report's Results
Log row into the checklist. CI runs the script against the firmware on the PC
(`tests/integration/test_run_checks.py`), never against a board.
