from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime

from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .ble import HuaweiChargerBleClient
from .const import (
    CONF_CONNECTED_SECONDS,
    CONF_COOLDOWN_SECONDS,
    CONF_PERIODIC_UPDATES,
    CONF_PRESERVE_LAST_VALUES,
    CONNECTION_STATE_CONNECTED,
    CONNECTION_STATE_COOLDOWN,
    CONNECTION_STATE_DISCONNECTED,
    DEFAULT_CONNECTED_SECONDS,
    DEFAULT_COOLDOWN_SECONDS,
    DEFAULT_PERIODIC_UPDATES,
    DEFAULT_PRESERVE_LAST_VALUES,
    DEVICE_NAME,
    DOMAIN,
    MANUFACTURER,
    MODEL,
    NAME,
    STALE_AFTER,
)
from .protocol import TelemetrySample

_LOGGER = logging.getLogger(__name__)
OUTPUT_CONFIRMATION_TIMEOUT = 5.0


class HuaweiChargerCoordinator(DataUpdateCoordinator[TelemetrySample | None]):
    """Hold latest charger telemetry and availability."""

    def __init__(self, hass, entry) -> None:
        super().__init__(hass, logger=_LOGGER, name=NAME)
        self.config_entry = entry
        self.address: str = entry.unique_id or entry.data["address"]
        self.connected = False
        self._last_sample_seen: datetime | None = None
        self._pending_output_state: bool | None = None
        self._pending_output_future: asyncio.Future[None] | None = None
        self._started = False
        self.connection_state = CONNECTION_STATE_DISCONNECTED
        self._periodic_updates = entry.options.get(CONF_PERIODIC_UPDATES, DEFAULT_PERIODIC_UPDATES)
        self._preserve_last_values = entry.options.get(
            CONF_PRESERVE_LAST_VALUES,
            DEFAULT_PRESERVE_LAST_VALUES,
        )
        self._connected_seconds = entry.options.get(
            CONF_CONNECTED_SECONDS,
            DEFAULT_CONNECTED_SECONDS,
        )
        self._cooldown_seconds = entry.options.get(
            CONF_COOLDOWN_SECONDS,
            DEFAULT_COOLDOWN_SECONDS,
        )
        self._connected_task: asyncio.Task[None] | None = None
        self._cooldown_task: asyncio.Task[None] | None = None
        self._planned_disconnect = False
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
            name=DEVICE_NAME,
            manufacturer=MANUFACTURER,
            model=MODEL,
        )

    @property
    def is_available(self) -> bool:
        if not self.connected or self._last_sample_seen is None:
            return False
        return datetime.now(UTC) - self._last_sample_seen <= STALE_AFTER

    @property
    def periodic_updates(self) -> bool:
        return self._periodic_updates

    @property
    def preserve_last_values(self) -> bool:
        return self._preserve_last_values

    @property
    def connected_seconds(self) -> int:
        return self._connected_seconds

    @property
    def cooldown_seconds(self) -> int:
        return self._cooldown_seconds

    async def async_start(self) -> None:
        if self._started:
            return
        self._started = True
        _LOGGER.info("Huawei charger coordinator start: address=%s", self.address)
        await self.client.start()

    async def async_stop(self) -> None:
        self._started = False
        self._cancel_timers()
        _LOGGER.info("Huawei charger coordinator stop: address=%s", self.address)
        await self.client.stop()

    def telemetry_available(self) -> bool:
        if self.data is None:
            return False
        if self.connection_state == CONNECTION_STATE_COOLDOWN:
            return True
        if self.connection_state == CONNECTION_STATE_DISCONNECTED:
            return self._preserve_last_values
        return self.is_available

    def control_available(self) -> bool:
        return self.is_available

    async def async_set_output_enabled(self, enabled: bool) -> None:
        if self._pending_output_future is not None:
            raise RuntimeError("Huawei charger output command already pending")

        future: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        self._pending_output_state = enabled
        self._pending_output_future = future
        try:
            await self.client.async_set_output_enabled(enabled)
            await asyncio.wait_for(future, timeout=OUTPUT_CONFIRMATION_TIMEOUT)
        except TimeoutError as err:
            raise TimeoutError("Huawei charger output state confirmation timeout") from err
        finally:
            if self._pending_output_future is future:
                self._pending_output_future = None
                self._pending_output_state = None

    async def async_reset_accumulated_stats(self) -> None:
        await self.client.async_reset_accumulated_stats()

    def _handle_sample(self, sample: TelemetrySample) -> None:
        previous_state = self.connection_state
        self.connected = True
        merged = dict(self.data or {})
        merged.update(sample)
        if "timestamp" in sample:
            self._last_sample_seen = datetime.now(UTC)
            self._confirm_pending_output(sample)
            if previous_state != CONNECTION_STATE_CONNECTED:
                self._planned_disconnect = False
            self._cancel_cooldown_task()
            self.connection_state = CONNECTION_STATE_CONNECTED
            if previous_state != CONNECTION_STATE_CONNECTED:
                _LOGGER.info("Huawei charger state -> connected: address=%s", self.address)
            if self._periodic_updates and previous_state != CONNECTION_STATE_CONNECTED:
                self._schedule_connected_window()
        self.async_set_updated_data(merged)

    def _handle_availability_changed(self, available: bool) -> None:
        self.connected = available and self._last_sample_seen is not None
        if not available:
            if self._planned_disconnect and self._periodic_updates and self.data is not None:
                self._planned_disconnect = False
                self.connection_state = CONNECTION_STATE_COOLDOWN
                _LOGGER.info("Huawei charger state -> cooldown: address=%s", self.address)
                self._cancel_connected_task()
                self._schedule_cooldown()
            else:
                self._planned_disconnect = False
                self._cancel_timers()
                self.connection_state = CONNECTION_STATE_DISCONNECTED
                _LOGGER.info("Huawei charger state -> disconnected: address=%s", self.address)
        self.async_update_listeners()

    async def _async_update_data(self) -> TelemetrySample | None:
        return self.data

    async def async_update_runtime_options(self, **updates) -> None:
        new_options = dict(self.config_entry.options)
        new_options.update(updates)
        self.hass.config_entries.async_update_entry(self.config_entry, options=new_options)
        self.config_entry = self.hass.config_entries.async_get_entry(self.config_entry.entry_id) or self.config_entry
        self._periodic_updates = new_options.get(CONF_PERIODIC_UPDATES, DEFAULT_PERIODIC_UPDATES)
        self._preserve_last_values = new_options.get(
            CONF_PRESERVE_LAST_VALUES,
            DEFAULT_PRESERVE_LAST_VALUES,
        )
        self._connected_seconds = new_options.get(CONF_CONNECTED_SECONDS, DEFAULT_CONNECTED_SECONDS)
        self._cooldown_seconds = new_options.get(CONF_COOLDOWN_SECONDS, DEFAULT_COOLDOWN_SECONDS)

        if not self._periodic_updates:
            self._planned_disconnect = False
            self._cancel_timers()
            if self.connection_state == CONNECTION_STATE_COOLDOWN:
                self.connection_state = CONNECTION_STATE_DISCONNECTED
            if self._started:
                await self.client.set_connection_enabled(True)
            self.async_update_listeners()
            return

        if self.connection_state == CONNECTION_STATE_CONNECTED and self.connected:
            self._schedule_connected_window()
        elif self.connection_state == CONNECTION_STATE_COOLDOWN:
            self._schedule_cooldown()
        self.async_update_listeners()

    def _confirm_pending_output(self, sample: TelemetrySample) -> None:
        future = self._pending_output_future
        desired = self._pending_output_state
        if future is None or future.done() or desired is None:
            return
        if sample.get("output_enabled") == desired:
            future.set_result(None)

    def _cancel_connected_task(self) -> None:
        task = self._connected_task
        self._connected_task = None
        if task is not None:
            task.cancel()

    def _cancel_cooldown_task(self) -> None:
        task = self._cooldown_task
        self._cooldown_task = None
        if task is not None:
            task.cancel()

    def _cancel_timers(self) -> None:
        self._cancel_connected_task()
        self._cancel_cooldown_task()

    def _schedule_connected_window(self) -> None:
        self._cancel_connected_task()
        self._connected_task = self.hass.async_create_background_task(
            self._async_connected_window(),
            f"hw_smart_charger_connected_window_{self.address}",
        )

    async def _async_connected_window(self) -> None:
        try:
            await asyncio.sleep(self._connected_seconds)
            if not self._periodic_updates or not self.connected or not self._started:
                return
            self._planned_disconnect = True
            _LOGGER.info(
                "Huawei charger connected window expired: address=%s connected_seconds=%s",
                self.address,
                self._connected_seconds,
            )
            await self.client.set_connection_enabled(False)
        except asyncio.CancelledError:
            raise
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug(
                "Huawei charger connected window stop failed: address=%s err=%s",
                self.address,
                err,
            )

    def _schedule_cooldown(self) -> None:
        self._cancel_cooldown_task()
        self._cooldown_task = self.hass.async_create_background_task(
            self._async_cooldown_wait(),
            f"hw_smart_charger_cooldown_{self.address}",
        )

    async def _async_cooldown_wait(self) -> None:
        try:
            await asyncio.sleep(self._cooldown_seconds)
            if not self._periodic_updates or not self._started:
                return
            _LOGGER.info(
                "Huawei charger cooldown expired: address=%s cooldown_seconds=%s",
                self.address,
                self._cooldown_seconds,
            )
            await self.client.set_connection_enabled(True)
        except asyncio.CancelledError:
            raise
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug(
                "Huawei charger cooldown reconnect failed: address=%s err=%s",
                self.address,
                err,
            )
