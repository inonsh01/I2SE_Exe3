"""Every firmware constant in one place (D12, D23, data-model.md)."""

SSID = "Elevator-ESP32"
PASSWORD = "elevator123"  # not a secret: keeps strangers off by accident (D12)
PORT = 5000
ALGORITHM = "smart"  # a key of elevator_core.allocation.ALGORITHMS
LED_PIN = 2  # the on-board LED of an ESP32 DevKit
GC_EVERY = 20  # requests between memory collections (research R3)
MEM_EVERY = 100  # requests between free-memory lines on USB
