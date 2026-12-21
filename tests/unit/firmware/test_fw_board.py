"""firmware/esp32/board.py with fake `network` and `machine` modules (008 research R2).

The real WiFi and LED are checked on the board (hardware checklist 1 and 2); this covers the
logic around them. CPython only.
"""
import importlib
import os
import sys
import types

import pytest

FW = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))), "firmware", "esp32")


class FakeWLAN:
    def __init__(self, interface, new_api=True):
        self.interface, self.new_api = interface, new_api
        self.settings = None
        self.on = False

    def active(self, value=None):
        if value is None:
            return self.on
        self.on = value

    def config(self, **kwargs):
        if not self.new_api and "ssid" in kwargs:
            raise ValueError("unknown config param")
        self.settings = kwargs

    def ifconfig(self):
        return ("192.168.4.1", "255.255.255.0", "192.168.4.1", "0.0.0.0")


class FakePin:
    OUT = 1

    def __init__(self, number, mode=None):
        self.number, self.level = number, 0

    def value(self, level=None):
        if level is None:
            return self.level
        self.level = int(bool(level))


class FakeTimer:
    PERIODIC = 2

    def __init__(self, number):
        self.callback = None

    def init(self, period, mode, callback):
        self.period, self.callback = period, callback

    def deinit(self):
        self.callback = None


class FakeNeoPixel:
    def __init__(self, pin, count):
        self.pin, self.pixels, self.shown = pin, [(0, 0, 0)] * count, None

    def __setitem__(self, index, color):
        self.pixels[index] = color

    def write(self):
        self.shown = self.pixels[0]


@pytest.fixture
def board(monkeypatch):
    made = []
    network = types.SimpleNamespace(AP_IF=1, WLAN=lambda i: made.append(FakeWLAN(i)) or made[-1])
    machine = types.SimpleNamespace(Pin=FakePin, Timer=FakeTimer)
    monkeypatch.setitem(sys.modules, "network", network)
    monkeypatch.setitem(sys.modules, "machine", machine)
    monkeypatch.setitem(sys.modules, "neopixel", types.SimpleNamespace(NeoPixel=FakeNeoPixel))
    monkeypatch.setattr(sys, "path", [FW] + sys.path)
    import time
    monkeypatch.setattr(time, "sleep_ms", lambda ms: None, raising=False)
    sys.modules.pop("board", None)
    module = importlib.import_module("board")
    module.made = made
    module.network = network
    yield module
    sys.modules.pop("board", None)


def test_access_point_uses_the_d12_settings(board):
    assert board.start_access_point("Elevator-ESP32", "elevator123") == "192.168.4.1"
    ap = board.made[0]
    assert ap.interface == 1 and ap.on
    assert ap.settings == {"ssid": "Elevator-ESP32", "key": "elevator123", "security": 3}


def test_access_point_falls_back_to_old_names(board):
    board.network.WLAN = lambda i: board.made.append(FakeWLAN(i, new_api=False)) or board.made[-1]
    board.start_access_point("Elevator-ESP32", "elevator123")
    assert board.made[0].settings == {"essid": "Elevator-ESP32", "password": "elevator123",
                                      "authmode": 3}


def test_led_blinks_while_waiting_and_stays_on_when_connected(board):
    led = board.Led(2)
    led.connected(False)
    assert led.timer.callback is not None
    led.timer.callback(led.timer)
    led.timer.callback(led.timer)
    assert led.pin.level == 0  # toggled twice
    led.connected(True)
    assert led.timer.callback is None and led.pin.level == 1
    led.connected(False)
    assert led.timer.callback is not None


def test_rgb_led_blinks_blue_while_waiting_and_is_green_when_connected(board):
    led = board.Led(8, rgb=True)
    assert led.pixel.pin.number == 8
    led.connected(False)
    led.timer.callback(led.timer)
    assert led.pixel.shown == board.RGB_WAITING  # blue
    led.timer.callback(led.timer)
    assert led.pixel.shown == (0, 0, 0)
    led.connected(True)
    assert led.timer.callback is None and led.pixel.shown == board.RGB_CONNECTED  # green
    assert board.RGB_WAITING[2] > 0 and board.RGB_CONNECTED[1] > 0


def test_settings_default_to_the_esp32_s3_board():
    sys.path.insert(0, FW)
    try:
        sys.modules.pop("settings", None)
        settings = importlib.import_module("settings")
        assert (settings.LED_PIN, settings.LED_RGB, settings.LED_SWAP_RG) == (21, True, True)
    finally:
        sys.path.remove(FW)
        sys.modules.pop("settings", None)


def test_rgb_led_with_red_and_green_swapped_still_shows_green_when_connected(board):
    led = board.Led(21, rgb=True, swap_rg=True)  # the ESP32-S3-Zero's LED takes red first
    led.connected(True)
    green = board.RGB_CONNECTED
    assert led.pixel.shown == (green[1], green[0], green[2])
    led.connected(False)
    led.timer.callback(led.timer)  # was lit (green), so this turns it off
    led.timer.callback(led.timer)
    assert led.pixel.shown == (green[1], green[0], green[2])  # the end-of-run green blink
    for _ in range(board.FINISH_TOGGLES):
        led.timer.callback(led.timer)
    if not led.lit:
        led.timer.callback(led.timer)
    assert led.pixel.shown == board.RGB_WAITING  # blue is the same either way


# --- LED states (013): red ready, blue WiFi client, green run, green blink at the end ----------

def lit_colors(led, toggles):
    """The colors shown on the toggles that light the LED."""
    seen = []
    for _ in range(toggles):
        led.timer.callback(led.timer)
        if led.lit:
            seen.append(led.pixel.shown)
    return seen


def test_red_blink_when_no_one_is_on_the_wifi_and_blue_when_someone_is(board):
    wifi = [False]
    led = board.Led(21, rgb=True, wifi=lambda: wifi[0])
    led.connected(False)
    assert set(lit_colors(led, 4)) == {board.RGB_READY}  # red
    wifi[0] = True
    assert set(lit_colors(led, 4)) == {board.RGB_WAITING}  # blue
    assert board.RGB_READY[0] > 0 and board.RGB_READY[1:] == (0, 0)


def test_green_blinks_after_a_run_then_back_to_the_wifi_color(board):
    led = board.Led(21, rgb=True, wifi=lambda: True)
    led.connected(False)
    led.connected(True)
    assert led.pixel.shown == board.RGB_CONNECTED
    led.connected(False)
    assert led.timer.callback is not None
    finish = lit_colors(led, board.FINISH_TOGGLES)
    assert finish and set(finish) == {board.RGB_CONNECTED}
    assert set(lit_colors(led, 4)) == {board.RGB_WAITING}


def test_no_green_blink_before_the_first_run(board):
    led = board.Led(21, rgb=True, wifi=lambda: True)
    led.connected(False)
    assert set(lit_colors(led, board.FINISH_TOGGLES)) == {board.RGB_WAITING}


def test_stations_connected_reads_the_access_point(board):
    class AP:
        def __init__(self, stations=None, connected=False):
            self.stations, self.connected = stations, connected

        def status(self, what):
            if self.stations is None:
                raise ValueError("unknown status param")
            assert what == "stations"
            return self.stations

        def isconnected(self):
            return self.connected

    for ap, expected in ((AP([(b"mac",)]), True), (AP([]), False), (AP(None, True), True)):
        board.network.WLAN = lambda i, ap=ap: ap
        assert board.stations_connected() is expected
