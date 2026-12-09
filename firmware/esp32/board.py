"""ESP32-only parts: the WiFi access point and the LED (D12, 008 research R2).

Not run in CI (there is no board there); checked with docs/testing/hardware-checklist.md.
"""
import time

import machine
import network

_BLINK_MS = 250


def start_access_point(ssid, password):
    """Start the board's own WiFi network (WPA2) and return its address, normally 192.168.4.1."""
    ap = network.WLAN(network.AP_IF)
    ap.active(True)
    try:  # MicroPython >= 1.20
        ap.config(ssid=ssid, key=password, security=3)
    except (TypeError, ValueError, OSError):  # older builds use the old names
        ap.config(essid=ssid, password=password, authmode=3)
    for _ in range(50):
        if ap.active():
            break
        time.sleep_ms(100)
    return ap.ifconfig()[0]


class Led:
    """Blinks while waiting for the simulator, stays on while it is connected (D12)."""

    def __init__(self, pin):
        self.pin = machine.Pin(pin, machine.Pin.OUT)
        self.timer = machine.Timer(0)
        self.blinking = False

    def _toggle(self, timer):
        self.pin.value(not self.pin.value())

    def connected(self, on):
        if on:
            if self.blinking:
                self.timer.deinit()
                self.blinking = False
            self.pin.value(1)
        elif not self.blinking:
            self.timer.init(period=_BLINK_MS, mode=machine.Timer.PERIODIC, callback=self._toggle)
            self.blinking = True
