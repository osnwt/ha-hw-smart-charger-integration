from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable

from bleak.backends.characteristic import BleakGATTCharacteristic
from bleak.backends.device import BLEDevice
from bleak.exc import BleakError
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection
from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant

from .const import (
    BLE_NOTIFY_SHORT_UUIDS,
    BLE_NOTIFY_UUID,
    BLE_SERVICE_UUID,
    BLE_WRITE_SHORT_UUIDS,
    BLE_WRITE_UUID,
    DEFAULT_BACKOFF_INITIAL,
    DEFAULT_BACKOFF_MAX,
    DEFAULT_POLL_INTERVAL,
)
from .protocol import (
    OUTPUT_CONTROL_OPCODE,
    POLL_TELEMETRY_FRAME,
    READ_VERSION_FRAME,
    RESET_ACCUMULATED_STATS_OPCODE,
    TelemetrySample,
    build_output_enabled_frame,
    build_reset_accumulated_stats_frame,
    parse_ack_frame,
    parse_frame,
)

_LOGGER = logging.getLogger(__name__)
ACK_TIMEOUT = 3.0
ACK_SUCCESS_STATUS = 0x01


class HuaweiChargerBleClient:
    """Persistent BLE poller for one Huawei/GuLi charger."""

    def __init__(
        self,
        hass: HomeAssistant,
        address: str,
        on_sample: Callable[[TelemetrySample], None],
        on_availability_changed: Callable[[bool], None],
        poll_interval: float = DEFAULT_POLL_INTERVAL,
    ) -> None:
        self.hass = hass
        self.address = address
        self._on_sample = on_sample
        self._on_availability_changed = on_availability_changed
        self._poll_interval = poll_interval
        self._task: asyncio.Task[None] | None = None
        self._client: BleakClientWithServiceCache | None = None
        self._write_char: BleakGATTCharacteristic | None = None
        self._write_lock = asyncio.Lock()
        self._pending_acks: dict[int, asyncio.Future[int]] = {}
        self._pending_frames: dict[str, asyncio.Future[TelemetrySample]] = {}
        self._stopped = False
        self._available = False
        self._connection_enabled = True
        self._connection_enabled_event = asyncio.Event()
        self._connection_enabled_event.set()

    async def start(self) -> None:
        if self._task is not None:
            return
        self._stopped = False
        _LOGGER.info("Huawei charger BLE start: address=%s", self.address)
        self._task = self.hass.async_create_background_task(
            self._run(),
            f"hw_smart_charger_ble_{self.address}",
        )

    async def stop(self) -> None:
        self._stopped = True
        _LOGGER.info("Huawei charger BLE stop: address=%s", self.address)
        task = self._task
        self._task = None
        if task is not None:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        await self._disconnect()
        self._set_available(False)

    async def _run(self) -> None:
        backoff = DEFAULT_BACKOFF_INITIAL
        _LOGGER.info("Huawei charger BLE loop started: address=%s", self.address)
        while not self._stopped:
            if not self._connection_enabled:
                backoff = DEFAULT_BACKOFF_INITIAL
                _LOGGER.info("Huawei charger BLE paused: address=%s", self.address)
                await self._connection_enabled_event.wait()
                _LOGGER.info("Huawei charger BLE resumed: address=%s", self.address)
                continue

            ble_device = bluetooth.async_ble_device_from_address(
                self.hass,
                self.address,
                connectable=True,
            )
            if ble_device is None:
                discovered = self._format_discovered_chargers()
                _LOGGER.info(
                    "Huawei charger BLE device not available: address=%s backoff=%s discovered=%s",
                    self.address,
                    backoff,
                    discovered or "none",
                )
                self._set_available(False)
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, DEFAULT_BACKOFF_MAX)
                continue

            disconnected_event = asyncio.Event()

            def _handle_disconnect(_: BleakClientWithServiceCache) -> None:
                disconnected_event.set()

            try:
                await self._connect_and_poll(ble_device, disconnected_event, _handle_disconnect)
                backoff = DEFAULT_BACKOFF_INITIAL
            except asyncio.CancelledError:
                raise
            except Exception as err:  # noqa: BLE001
                _LOGGER.warning("Huawei charger connection failed for %s: %s", self.address, err)
                self._set_available(False)
                await self._disconnect()
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, DEFAULT_BACKOFF_MAX)

    async def _connect_and_poll(
        self,
        ble_device: BLEDevice,
        disconnected_event: asyncio.Event,
        disconnected_callback: Callable[[BleakClientWithServiceCache], None],
    ) -> None:
        _LOGGER.info("Huawei charger connecting: address=%s", self.address)
        client = await establish_connection(
            BleakClientWithServiceCache,
            ble_device,
            self.address,
            disconnected_callback=disconnected_callback,
            max_attempts=1,
        )
        self._client = client
        _LOGGER.info("Huawei charger connected: address=%s", self.address)

        notify_char = self._find_characteristic(client, BLE_NOTIFY_SHORT_UUIDS, "notify")
        if notify_char is None:
            notify_char = client.services.get_characteristic(BLE_NOTIFY_UUID)
        if notify_char is None:
            raise BleakError(f"Notify characteristic {BLE_NOTIFY_UUID} not found")

        write_char = self._find_characteristic(client, BLE_WRITE_SHORT_UUIDS, "write")
        if write_char is None:
            write_char = client.services.get_characteristic(BLE_WRITE_UUID)
        if write_char is None:
            raise BleakError(f"Write characteristic {BLE_WRITE_UUID} not found")
        self._write_char = write_char

        def _notification_handler(_: BleakGATTCharacteristic, data: bytearray) -> None:
            raw = bytes(data)
            _LOGGER.debug("Huawei charger notify: address=%s data=%s", self.address, raw.hex(" "))
            if self._handle_ack(raw):
                return
            sample = parse_frame(raw)
            if sample is None:
                _LOGGER.debug(
                    "Huawei charger ignored notify frame: address=%s data=%s",
                    self.address,
                    raw.hex(" "),
                )
                return
            self._handle_pending_frame(sample)
            service_info = bluetooth.async_last_service_info(
                self.hass,
                self.address,
                connectable=True,
            )
            if service_info is not None and service_info.rssi is not None:
                sample["rssi"] = service_info.rssi
            self._set_available(True)
            self._on_sample(sample)

        await client.start_notify(notify_char, _notification_handler)
        _LOGGER.info(
            "Huawei charger notify started: address=%s notify=%s write=%s",
            self.address,
            notify_char.uuid,
            write_char.uuid,
        )
        await self._read_version(client, write_char)

        poll_task = self.hass.async_create_background_task(
            self._poll_loop(client, write_char, disconnected_event),
            f"hw_smart_charger_poll_{self.address}",
        )
        try:
            await disconnected_event.wait()
        finally:
            poll_task.cancel()
            await asyncio.gather(poll_task, return_exceptions=True)
            self._set_available(False)
            try:
                await client.stop_notify(notify_char)
            except Exception:  # noqa: BLE001
                pass
            await self._disconnect()

    async def async_set_output_enabled(self, enabled: bool) -> None:
        client = self._client
        write_char = self._write_char
        if client is None or write_char is None or not client.is_connected:
            raise BleakError("Huawei charger is not connected")
        await self._write_and_wait_ack(
            client,
            write_char,
            build_output_enabled_frame(enabled),
            OUTPUT_CONTROL_OPCODE,
        )

    async def async_reset_accumulated_stats(self) -> None:
        client = self._client
        write_char = self._write_char
        if client is None or write_char is None or not client.is_connected:
            raise BleakError("Huawei charger is not connected")
        await self._write_and_wait_ack(
            client,
            write_char,
            build_reset_accumulated_stats_frame(),
            RESET_ACCUMULATED_STATS_OPCODE,
        )

    async def _read_version(
        self,
        client: BleakClientWithServiceCache,
        write_char: BleakGATTCharacteristic,
    ) -> None:
        try:
            await self._write_and_wait_frame(
                client,
                write_char,
                READ_VERSION_FRAME,
                "version",
                timeout=1.5,
            )
        except (BleakError, TimeoutError):
            return

    async def _poll_loop(
        self,
        client: BleakClientWithServiceCache,
        write_char: BleakGATTCharacteristic,
        disconnected_event: asyncio.Event,
    ) -> None:
        while not self._stopped and client.is_connected and not disconnected_event.is_set():
            await self._write(client, write_char, POLL_TELEMETRY_FRAME)
            await asyncio.sleep(self._poll_interval)

    async def _write(
        self,
        client: BleakClientWithServiceCache,
        characteristic: BleakGATTCharacteristic,
        data: bytes,
    ) -> None:
        _LOGGER.debug("Huawei charger write: address=%s data=%s", self.address, data.hex(" "))
        async with self._write_lock:
            await client.write_gatt_char(characteristic, data, response=True)

    async def _write_and_wait_ack(
        self,
        client: BleakClientWithServiceCache,
        characteristic: BleakGATTCharacteristic,
        data: bytes,
        opcode: int,
    ) -> None:
        if opcode in self._pending_acks:
            raise BleakError(f"Huawei charger command 0x{opcode:02x} already pending")
        future: asyncio.Future[int] = asyncio.get_running_loop().create_future()
        self._pending_acks[opcode] = future
        try:
            await self._write(client, characteristic, data)
            status = await asyncio.wait_for(future, timeout=ACK_TIMEOUT)
        except TimeoutError as err:
            raise BleakError(f"Huawei charger command 0x{opcode:02x} ACK timeout") from err
        finally:
            self._pending_acks.pop(opcode, None)

        if status != ACK_SUCCESS_STATUS:
            raise BleakError(
                f"Huawei charger command 0x{opcode:02x} failed with ACK status 0x{status:02x}"
            )

    async def _write_and_wait_frame(
        self,
        client: BleakClientWithServiceCache,
        characteristic: BleakGATTCharacteristic,
        data: bytes,
        frame_type: str,
        timeout: float,
    ) -> TelemetrySample:
        if frame_type in self._pending_frames:
            raise BleakError(f"Huawei charger frame {frame_type} already pending")
        future: asyncio.Future[TelemetrySample] = asyncio.get_running_loop().create_future()
        self._pending_frames[frame_type] = future
        try:
            await self._write(client, characteristic, data)
            return await asyncio.wait_for(future, timeout=timeout)
        finally:
            self._pending_frames.pop(frame_type, None)

    def _handle_ack(self, data: bytes) -> bool:
        ack = parse_ack_frame(data)
        if ack is None:
            return False
        future = self._pending_acks.get(ack.opcode)
        if future is None:
            _LOGGER.debug(
                "Huawei charger unsolicited ACK: address=%s opcode=0x%02x status=0x%02x",
                self.address,
                ack.opcode,
                ack.status,
            )
            return True
        if not future.done():
            future.set_result(ack.status)
        return True

    def _handle_pending_frame(self, sample: TelemetrySample) -> None:
        frame_type = sample.get("frame_type")
        if not isinstance(frame_type, str):
            return
        future = self._pending_frames.get(frame_type)
        if future is not None and not future.done():
            future.set_result(sample)

    async def _disconnect(self) -> None:
        client = self._client
        self._client = None
        self._write_char = None
        for future in self._pending_acks.values():
            if not future.done():
                future.set_exception(BleakError("Huawei charger disconnected"))
        self._pending_acks.clear()
        for future in self._pending_frames.values():
            if not future.done():
                future.set_exception(BleakError("Huawei charger disconnected"))
        self._pending_frames.clear()
        if client is not None and client.is_connected:
            try:
                await client.disconnect()
            except Exception:  # noqa: BLE001
                pass

    def _find_characteristic(
        self,
        client: BleakClientWithServiceCache,
        short_uuids: tuple[str, ...],
        required_property: str,
    ) -> BleakGATTCharacteristic | None:
        required = required_property.lower()
        for short_uuid in short_uuids:
            prefix = f"0000{short_uuid.lower()}"
            for service in client.services:
                for char in service.characteristics:
                    if not char.uuid.lower().startswith(prefix):
                        continue
                    if required not in {prop.lower() for prop in char.properties}:
                        continue
                    return char
        return None

    def _format_discovered_chargers(self) -> str:
        candidates: list[str] = []
        service_uuid = BLE_SERVICE_UUID.lower()
        service_uuid_compact = service_uuid.replace("-", "")
        for info in bluetooth.async_discovered_service_info(self.hass, connectable=True):
            name = info.name or "unknown"
            service_uuids = {uuid.lower() for uuid in info.service_uuids}
            compact_service_uuids = {uuid.replace("-", "").lower() for uuid in service_uuids}
            looks_supported = (
                name.lower().startswith("hwcdq")
                or "hw charger" in name.lower()
                or service_uuid in service_uuids
                or service_uuid_compact in compact_service_uuids
                or "ffe1" in service_uuids
                or "ffe1" in compact_service_uuids
            )
            if not looks_supported:
                continue
            candidates.append(f"{name} ({info.address}, rssi={info.rssi})")
        return "; ".join(candidates)

    def _set_available(self, available: bool) -> None:
        if self._available == available:
            return
        self._available = available
        self._on_availability_changed(available)

    async def set_connection_enabled(self, enabled: bool) -> None:
        if self._connection_enabled == enabled:
            return
        self._connection_enabled = enabled
        if enabled:
            self._connection_enabled_event.set()
            return

        self._connection_enabled_event.clear()
        await self._disconnect()
        self._set_available(False)
