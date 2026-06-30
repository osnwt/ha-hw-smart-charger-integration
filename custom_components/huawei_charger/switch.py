from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_PERIODIC_UPDATES, CONF_PRESERVE_LAST_VALUES, DOMAIN
from .coordinator import HuaweiChargerCoordinator


@dataclass(frozen=True, kw_only=True)
class HuaweiChargerSwitchDescription(SwitchEntityDescription):
    option_key: str | None = None


SWITCHES: tuple[HuaweiChargerSwitchDescription, ...] = (
    HuaweiChargerSwitchDescription(
        key="output",
        translation_key="output",
    ),
    HuaweiChargerSwitchDescription(
        key="periodic_updates",
        translation_key="periodic_updates",
        option_key=CONF_PERIODIC_UPDATES,
        entity_category=EntityCategory.CONFIG,
    ),
    HuaweiChargerSwitchDescription(
        key="preserve_last_values",
        translation_key="preserve_last_values",
        option_key=CONF_PRESERVE_LAST_VALUES,
        entity_category=EntityCategory.CONFIG,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: HuaweiChargerCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(HuaweiChargerSwitchEntity(coordinator, entry, description) for description in SWITCHES)


class HuaweiChargerSwitchEntity(
    CoordinatorEntity[HuaweiChargerCoordinator],
    SwitchEntity,
):
    _attr_has_entity_name = True
    entity_description: HuaweiChargerSwitchDescription

    def __init__(
        self,
        coordinator: HuaweiChargerCoordinator,
        entry: ConfigEntry,
        description: HuaweiChargerSwitchDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = coordinator.device_info

    @property
    def available(self) -> bool:
        if self.entity_description.key == "output":
            return self.coordinator.control_available()
        return True

    @property
    def is_on(self) -> bool | None:
        if self.entity_description.key == "periodic_updates":
            return self.coordinator.periodic_updates
        if self.entity_description.key == "preserve_last_values":
            return self.coordinator.preserve_last_values
        data = self.coordinator.data or {}
        value = data.get("output_enabled")
        if value is None:
            return None
        return bool(value)

    async def async_turn_off(self, **kwargs) -> None:
        if self.entity_description.key == "output":
            await self._async_set_output(False)
            return
        await self.coordinator.async_update_runtime_options(
            **{self.entity_description.option_key: False}
        )

    async def async_turn_on(self, **kwargs) -> None:
        if self.entity_description.key == "output":
            await self._async_set_output(True)
            return
        await self.coordinator.async_update_runtime_options(
            **{self.entity_description.option_key: True}
        )

    async def _async_set_output(self, enabled: bool) -> None:
        try:
            await self.coordinator.async_set_output_enabled(enabled)
        except Exception as err:  # noqa: BLE001
            raise HomeAssistantError("Failed to write charger output state") from err
