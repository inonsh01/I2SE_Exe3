"""ESP32-only parts: the WiFi access point and the LED (D12, 008 research R2).

Not run in CI (there is no board there); checked with docs/testing/hardware-checklist.md.
"""
import time

import machine
import network

_BLINK_MS = 250
FINISH_TOGGLES = 12  # after a run, green blinks this many toggles (3 s) before the usual blink
RGB_READY = (40, 0, 0)  # dim red blinking: ready, no one on the WiFi
RGB_WAITING = (0, 0, 40)  # dim blue blinking: a PC is on the WiFi, no simulator yet
RGB_CONNECTED = (0, 40, 0)  # dim green: steady during a run, blinking just after it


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


def stations_connected():
    """True if a PC is connected to the board's WiFi network."""
    ap = network.WLAN(network.AP_IF)
    try:
        return len(ap.status("stations")) > 0
    except (ValueError, OSError, TypeError):  # builds without the "stations" status
        return bool(ap.isconnected())


class Led:
    """Shows the board's state (D12, 013).

    rgb=False: a plain LED on `pin` that blinks while waiting and stays on during a run.
    rgb=True: one WS2812 color LED on `pin` (ESP32-S3 boards). It blinks red when no one is on
    the WiFi (`wifi()` false), blue when a PC is on it, is green during a run, and blinks green for
    3 s after a run. swap_rg=True for an LED that takes red before green (the ESP32-S3-Zero's).
    Without `wifi`, waiting is shown blue.
    """

    def __init__(self, pin, rgb=False, swap_rg=False, wifi=None):
        self.rgb = rgb
        self.swap_rg = swap_rg
        self.wifi = wifi
        if rgb:
            import neopixel  # in every MicroPython ESP32 build
            self.pixel = neopixel.NeoPixel(machine.Pin(pin), 1)
            self.color = RGB_WAITING
            self.lit = False
        else:
            self.pin = machine.Pin(pin, machine.Pin.OUT)
        self.timer = machine.Timer(0)
        self.blinking = False
        self.running = False  # a simulator is connected
        self.finish_left = 0

    def _show(self, on):
        if self.rgb:
            self.lit = on
            r, g, b = self.color if on else (0, 0, 0)
            self.pixel[0] = (g, r, b) if self.swap_rg else (r, g, b)
            self.pixel.write()
        else:
            self.pin.value(1 if on else 0)

    def _waiting_color(self):
        if self.finish_left > 0:
            self.finish_left -= 1
            return RGB_CONNECTED
        if self.wifi is None:
            return RGB_WAITING
        try:
            return RGB_WAITING if self.wifi() else RGB_READY
        except Exception:  # never let the LED stop the server
            return RGB_WAITING

    def _toggle(self, timer):
        if self.rgb:
            self.color = self._waiting_color()
            self._show(not self.lit)
        else:
            self._show(not self.pin.value())

    def connected(self, on):
        if on:
            if self.blinking:
                self.timer.deinit()
                self.blinking = False
            self.running = True
            self.color = RGB_CONNECTED
            self._show(True)
        else:
            if self.running:
                self.finish_left = FINISH_TOGGLES
                self.running = False
            if not self.blinking:
                self.timer.init(period=_BLINK_MS, mode=machine.Timer.PERIODIC,
                                callback=self._toggle)
                self.blinking = True
