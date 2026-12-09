"""Helpers: run the firmware's server (firmware/esp32/local.py) on the PC as a subprocess."""
import contextlib
import os
import shutil
import socket
import subprocess
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LOCAL = os.path.join(ROOT, "firmware", "esp32", "local.py")
CONFIG = os.path.join(ROOT, "contracts", "example.config.json")

# The interpreters the firmware loop is tested under: MicroPython when installed, and CPython.
INTERPRETERS = [name for name in ("micropython",) if shutil.which(name)] + ["cpython"]


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def command(interpreter, *args):
    exe = shutil.which("micropython") if interpreter == "micropython" else sys.executable
    return [exe, LOCAL] + list(args)


@contextlib.contextmanager
def running_firmware(interpreter, algo=None):
    """Start local.py on a free port; yield (port, log lines). Stopped at the end."""
    port = free_port()
    args = ["--port", str(port)] + (["--algo", algo] if algo else [])
    proc = subprocess.Popen(command(interpreter, *args), stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, cwd=ROOT)
    lines = []
    ready = threading.Event()

    def read():
        for line in proc.stdout:
            lines.append(line.rstrip("\n"))
            if line.startswith("listening on"):
                ready.set()

    threading.Thread(target=read, daemon=True).start()
    try:
        if not ready.wait(10):
            raise RuntimeError("firmware did not start: %r" % lines)
        yield port, lines
    except BaseException:
        print("firmware log (%s):\n  %s" % (interpreter, "\n  ".join(lines)))  # shown on failure
        raise
    finally:
        proc.terminate()
        try:
            proc.wait(5)
        except subprocess.TimeoutExpired:
            proc.kill()


def wait_until(predicate, timeout=5.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end and not predicate():
        time.sleep(0.02)
    return predicate()
