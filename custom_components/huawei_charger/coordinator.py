from __future__ import annotations

import logging
from datetime import UTC, datetime

from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .ble import HuaweiChargerBleClient
from .const import DOMAIN, MANUFACTURER, MODEL, NAME, STALE_AFTER
from .protocol import TelemetrySample

_LOGGER = logging.getLogger(__name__)


class HuaweiChargerCoordinator(DataUpdateCoordinator[TelemetrySample | None]):
    """Hold latest charger telemetry and availability."""

    def __init__(self, hass, entry) -> None:
        super().__init__(hass, logger=_LOGGER, name=NAME)
        self.config_entry = entry
        self.address: str = entry.unique_id or entry.data["address"]
        self.connected = False
        self._last_sample_seen: datetime | None = None
        self._started = False
        self.client = HuaweiChargerBleClient(
            hass=hass,
            address=self.address,
            on_sample=self._handle_sample,
            on_availability_changed=self._handle_availability_changed,
        )
        self.data = None

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, self.address)},
            connections={(CONNECTION_BLUETOOTH, self.address)},
            name=self.config_entry.title or NAME,
            manufacturer=MANUFACTURER,
            model=MODEL,
        )

    @property
    def is_available(self) -> bool:
        if not self.connected or self._last_sample_seen is None:
            return False
        return datetime.now(UTC) - self._last_sample_seen <= STALE_AFTER

    async def async_start(self) -> None:
        if self._started:
            return
        self._started = True
        _LOGGER.info("Huawei charger coordinator start: address=%s", self.address)
        await self.client.start()

    async def async_stop(self) -> None:
        self._started = False
        _LOGGER.info("Huawei charger coordinator stop: address=%s", self.address)
        await self.client.stop()

    def telemetry_available(self) -> bool:
        return self.data is not None and self.is_available

    def _handle_sample(self, sample: TelemetrySample) -> None:
        self.connected = True
        self._last_sample_seen = datetime.now(UTC)
        self.async_set_updated_data(sample)

    def _handle_availability_changed(self, available: bool) -> None:
        self.connected = available and self._last_sample_seen is not None
        self.async_update_listeners()

    async def _async_update_data(self) -> TelemetrySample | None:
        return self.data
