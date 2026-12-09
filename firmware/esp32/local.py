"""Run the firmware's server on the PC, without the board (008 research R4).

    micropython firmware/esp32/local.py [--port 5000] [--algo smart]
    python firmware/esp32/local.py ...

Same server loop as on the ESP32 (server.py), listening on 127.0.0.1 with no WiFi and no LED.
The tests run whole simulations against it. Exit code 2 for a bad option.
"""
import sys

_HERE = __file__.rpartition("/")[0] or "."
_ROOT = _HERE + "/../.."
for path in (_HERE, _ROOT + "/src"):
    if path not in sys.path:
        sys.path.insert(0, path)

import server  # noqa: E402
import settings  # noqa: E402
from elevator_core.allocation import ALGORITHMS  # noqa: E402

USAGE = "usage: local.py [--port N] [--algo %s]" % "|".join(sorted(ALGORITHMS))


def parse(argv):
    """(port, algorithm) from the command line; raises ValueError on a bad option."""
    port, algo = settings.PORT, settings.ALGORITHM
    i = 0
    while i < len(argv):
        option = argv[i]
        if option not in ("--port", "--algo") or i + 1 >= len(argv):
            raise ValueError("unknown or incomplete option %r" % option)
        value = argv[i + 1]
        if option == "--port":
            if not value.isdigit() or not 0 < int(value) < 65536:
                raise ValueError("bad port %r" % value)
            port = int(value)
        else:
            if value not in ALGORITHMS:
                raise ValueError("unknown algorithm %r" % value)
            algo = value
        i += 2
    return port, algo


def log(line):
    print(line)
    flush = getattr(sys.stdout, "flush", None)
    if flush is not None:
        flush()


def main(argv):
    try:
        port, algo = parse(argv)
    except ValueError as e:
        print("local.py: error: %s\n%s" % (e, USAGE))
        sys.exit(2)
    log(server.runtime_text())
    listener = server.open_listener(port, "127.0.0.1")
    log("listening on 127.0.0.1:%d (%s)" % (port, algo))
    try:
        server.serve_forever(listener, ALGORITHMS[algo], log)
    except KeyboardInterrupt:
        log("stopped")
    finally:
        listener.close()


main(sys.argv[1:])
