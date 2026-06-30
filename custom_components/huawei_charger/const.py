from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "huawei_charger"
NAME: Final = "Huawei Charger Integration"
MANUFACTURER: Final = "GuLi"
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
