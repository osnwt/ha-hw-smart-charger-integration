from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "hw_smart_charger"
NAME: Final = "HW Smart Charger"
DEVICE_NAME: Final = "HW Smart Charger"
MANUFACTURER: Final = "OEM"
MODEL: Final = "HW Smart Charger"

BLE_SERVICE_UUID: Final = "0000ffe1-0000-1000-8000-00805f9b34fb"
BLE_NOTIFY_UUID: Final = "0000ffe2-0000-1000-8000-00805f9b34fb"
BLE_WRITE_UUID: Final = "0000ffe3-0000-1000-8000-00805f9b34fb"
BLE_NOTIFY_SHORT_UUIDS: Final = ("ffe2",)
BLE_WRITE_SHORT_UUIDS: Final = ("ffe3",)

DEFAULT_BACKOFF_INITIAL: Final = 3
DEFAULT_BACKOFF_MAX: Final = 60
DEFAULT_POLL_INTERVAL: Final = 1.0
STALE_AFTER: Final = timedelta(seconds=10)

CONF_POLL_INTERVAL: Final = "poll_interval"
CONF_PERIODIC_UPDATES: Final = "periodic_updates"
CONF_PRESERVE_LAST_VALUES: Final = "preserve_last_values"
CONF_CONNECTED_SECONDS: Final = "connected_seconds"
CONF_COOLDOWN_SECONDS: Final = "cooldown_seconds"

DEFAULT_PERIODIC_UPDATES: Final = False
DEFAULT_PRESERVE_LAST_VALUES: Final = False
DEFAULT_CONNECTED_SECONDS: Final = 10
DEFAULT_COOLDOWN_SECONDS: Final = 60

MIN_CONNECTED_SECONDS: Final = 5
MAX_CONNECTED_SECONDS: Final = 3600
MIN_COOLDOWN_SECONDS: Final = 5
MAX_COOLDOWN_SECONDS: Final = 3600

CONNECTION_STATE_CONNECTED: Final = "connected"
CONNECTION_STATE_DISCONNECTED: Final = "disconnected"
CONNECTION_STATE_COOLDOWN: Final = "cooldown"
