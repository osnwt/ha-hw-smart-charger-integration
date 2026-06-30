from __future__ import annotations

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import HuaweiChargerCoordinator


RESET_ACCUMULATED_STATS_BUTTON = ButtonEntityDescription(
    key="reset_accumulated_stats",
    translation_key="reset_accumulated_stats",
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: HuaweiChargerCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([HuaweiChargerResetAccumulatedStatsButton(coordinator, entry)])


class HuaweiChargerResetAccumulatedStatsButton(
    CoordinatorEntity[HuaweiChargerCoordinator],
    ButtonEntity,
):
    _attr_has_entity_name = True
    entity_description = RESET_ACCUMULATED_STATS_BUTTON

    def __init__(
        self,
        coordinator: HuaweiChargerCoordinator,
        entry: ConfigEntry,
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_reset_accumulated_stats"
        self._attr_device_info = coordinator.device_info

    @property
    def available(self) -> bool:
        return self.coordinator.telemetry_available()

    async def async_press(self) -> None:
        try:
            await self.coordinator.async_reset_accumulated_stats()
        except Exception as err:  # noqa: BLE001
            raise HomeAssistantError("Failed to reset accumulated charger statistics") from err
