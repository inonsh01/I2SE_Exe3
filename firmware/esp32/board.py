"""ESP32-only parts: the WiFi access point and the LED (D12, 008 research R2).

Not run in CI (there is no board there); checked with docs/testing/hardware-checklist.md.
"""
import time

import machine
import network

_BLINK_MS = 250
RGB_WAITING = (0, 0, 40)  # dim blue while waiting for the simulator
RGB_CONNECTED = (0, 40, 0)  # dim green while it is connected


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
    """Blinks while waiting for the simulator, stays on while it is connected (D12).

    rgb=False: a plain LED on `pin`. rgb=True: one WS2812 color LED on `pin` (ESP32-S3 boards),
    blinking blue while waiting and green while connected. swap_rg=True for an LED that takes red
    before green (the ESP32-S3-Zero's), so the colors still come out right.
    """

    def __init__(self, pin, rgb=False, swap_rg=False):
        self.rgb = rgb
        self.swap_rg = swap_rg
        if rgb:
            import neopixel  # in every MicroPython ESP32 build
            self.pixel = neopixel.NeoPixel(machine.Pin(pin), 1)
            self.color = RGB_WAITING
            self.lit = False
        else:
            self.pin = machine.Pin(pin, machine.Pin.OUT)
        self.timer = machine.Timer(0)
        self.blinking = False

    def _show(self, on):
        if self.rgb:
            self.lit = on
            r, g, b = self.color if on else (0, 0, 0)
            self.pixel[0] = (g, r, b) if self.swap_rg else (r, g, b)
            self.pixel.write()
        else:
            self.pin.value(1 if on else 0)

    def _toggle(self, timer):
        self._show(not (self.lit if self.rgb else self.pin.value()))

    def connected(self, on):
        if on:
            if self.blinking:
                self.timer.deinit()
                self.blinking = False
            self.color = RGB_CONNECTED
            self._show(True)
        elif not self.blinking:
            self.color = RGB_WAITING
            self.timer.init(period=_BLINK_MS, mode=machine.Timer.PERIODIC, callback=self._toggle)
            self.blinking = True
