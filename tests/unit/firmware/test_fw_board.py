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

    def __init__(self, number, mode):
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


@pytest.fixture
def board(monkeypatch):
    made = []
    network = types.SimpleNamespace(AP_IF=1, WLAN=lambda i: made.append(FakeWLAN(i)) or made[-1])
    machine = types.SimpleNamespace(Pin=FakePin, Timer=FakeTimer)
    monkeypatch.setitem(sys.modules, "network", network)
    monkeypatch.setitem(sys.modules, "machine", machine)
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
