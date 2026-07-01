from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONF_CONNECTED_SECONDS,
    CONF_COOLDOWN_SECONDS,
    DOMAIN,
    MAX_CONNECTED_SECONDS,
    MAX_COOLDOWN_SECONDS,
    MIN_CONNECTED_SECONDS,
    MIN_COOLDOWN_SECONDS,
)
from .coordinator import HuaweiChargerCoordinator


@dataclass(frozen=True, kw_only=True)
class HuaweiChargerNumberDescription(NumberEntityDescription):
    option_key: str


NUMBERS: tuple[HuaweiChargerNumberDescription, ...] = (
    HuaweiChargerNumberDescription(
        key="connected_seconds",
        translation_key="connected_seconds",
        option_key=CONF_CONNECTED_SECONDS,
        native_min_value=MIN_CONNECTED_SECONDS,
        native_max_value=MAX_CONNECTED_SECONDS,
        native_step=1,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        device_class=NumberDeviceClass.DURATION,
        entity_category=EntityCategory.CONFIG,
    ),
    HuaweiChargerNumberDescription(
        key="cooldown_seconds",
        translation_key="cooldown_seconds",
        option_key=CONF_COOLDOWN_SECONDS,
        native_min_value=MIN_COOLDOWN_SECONDS,
        native_max_value=MAX_COOLDOWN_SECONDS,
        native_step=1,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        device_class=NumberDeviceClass.DURATION,
        entity_category=EntityCategory.CONFIG,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: HuaweiChargerCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(HuaweiChargerNumber(coordinator, entry, description) for description in NUMBERS)


class HuaweiChargerNumber(
    CoordinatorEntity[HuaweiChargerCoordinator],
    NumberEntity,
):
    entity_description: HuaweiChargerNumberDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: HuaweiChargerCoordinator,
        entry: ConfigEntry,
        description: HuaweiChargerNumberDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = coordinator.device_info

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self) -> float:
        if self.entity_description.option_key == CONF_CONNECTED_SECONDS:
            return float(self.coordinator.connected_seconds)
        return float(self.coordinator.cooldown_seconds)

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_update_runtime_options(
            **{self.entity_description.option_key: int(value)}
        )
