from __future__ import annotations

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import HuaweiChargerCoordinator


OUTPUT_SWITCH = SwitchEntityDescription(
    key="output",
    translation_key="output",
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: HuaweiChargerCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([HuaweiChargerOutputSwitch(coordinator, entry)])


class HuaweiChargerOutputSwitch(
    CoordinatorEntity[HuaweiChargerCoordinator],
    SwitchEntity,
):
    _attr_has_entity_name = True
    entity_description = OUTPUT_SWITCH

    def __init__(
        self,
        coordinator: HuaweiChargerCoordinator,
        entry: ConfigEntry,
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_output"
        self._attr_device_info = coordinator.device_info

    @property
    def available(self) -> bool:
        return self.coordinator.telemetry_available()

    @property
    def is_on(self) -> bool | None:
        data = self.coordinator.data or {}
        value = data.get("output_enabled")
        if value is None:
            return None
        return bool(value)

    async def async_turn_on(self, **kwargs) -> None:
        await self._async_set_output(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._async_set_output(False)

    async def _async_set_output(self, enabled: bool) -> None:
        try:
            await self.coordinator.async_set_output_enabled(enabled)
        except Exception as err:  # noqa: BLE001
            raise HomeAssistantError("Failed to write charger output state") from err
