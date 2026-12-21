"""Every firmware constant in one place (D12, D23, data-model.md)."""

SSID = "Elevator-ESP32"
PASSWORD = "elevator123"  # not a secret: keeps strangers off by accident (D12)
PORT = 5000
ALGORITHM = "smart"  # a key of elevator_core.allocation.ALGORITHMS
LED_PIN = 21  # the color LED of the course's ESP32-S3-Zero; a classic ESP32 DevKit: 2
LED_RGB = True  # a WS2812 color LED; a classic ESP32 DevKit's plain LED: False
LED_SWAP_RG = True  # the S3-Zero's LED takes red before green; ignored for a plain LED
GC_EVERY = 20  # requests between memory collections (research R3)
MEM_EVERY = 100  # requests between free-memory lines on USB
