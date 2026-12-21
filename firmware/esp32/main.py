"""Runs on power-up: access point, LED, then the algorithm server forever (D12, D23).

The board's filesystem holds elevator_core/ and these firmware files (scripts/esp32_upload.sh).
"""
import board
import server
import settings
from elevator_core.allocation import ALGORITHMS


def log(line):
    print(line)  # over USB, visible with `mpremote`


def main():
    log(server.runtime_text())  # tested on MicroPython 1.26 to 1.29 (README)
    led = board.Led(settings.LED_PIN, rgb=settings.LED_RGB, swap_rg=settings.LED_SWAP_RG,
                    wifi=board.stations_connected)
    led.connected(False)
    address = board.start_access_point(settings.SSID, settings.PASSWORD)
    log("access point %s at %s" % (settings.SSID, address))
    listener = server.open_listener(settings.PORT)
    log("listening on %s:%d (%s)" % (address, settings.PORT, settings.ALGORITHM))
    server.serve_forever(listener, ALGORITHMS[settings.ALGORITHM], log, led=led)


main()
