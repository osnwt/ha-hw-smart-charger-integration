from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import HuaweiChargerCoordinator


@dataclass(frozen=True, kw_only=True)
class HuaweiChargerBinarySensorDescription(BinarySensorEntityDescription):
    value_key: str


BINARY_SENSORS: Final = (
    HuaweiChargerBinarySensorDescription(
        key="output_enabled",
        translation_key="output_enabled",
        value_key="output_enabled",
        device_class=BinarySensorDeviceClass.POWER,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: HuaweiChargerCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        HuaweiChargerBinarySensor(coordinator, entry, description)
        for description in BINARY_SENSORS
    )


class HuaweiChargerBinarySensor(
    CoordinatorEntity[HuaweiChargerCoordinator],
    BinarySensorEntity,
):
    entity_description: HuaweiChargerBinarySensorDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: HuaweiChargerCoordinator,
        entry: ConfigEntry,
        description: HuaweiChargerBinarySensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = coordinator.device_info

    @property
    def available(self) -> bool:
        return self.coordinator.telemetry_available()

    @property
    def is_on(self) -> bool | None:
        data = self.coordinator.data or {}
        value = data.get(self.entity_description.value_key)
        if value is None:
            return None
        return bool(value)
