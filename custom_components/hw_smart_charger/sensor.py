from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    EntityCategory,
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfPower,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import HuaweiChargerCoordinator


@dataclass(frozen=True, kw_only=True)
class HuaweiChargerSensorDescription(SensorEntityDescription):
    value_key: str


SENSORS: Final = (
    HuaweiChargerSensorDescription(
        key="connection_state",
        translation_key="connection_state",
        value_key="connection_state",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:bluetooth",
    ),
    HuaweiChargerSensorDescription(
        key="input_voltage",
        translation_key="input_voltage",
        value_key="input_voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
    ),
    HuaweiChargerSensorDescription(
        key="input_current",
        translation_key="input_current",
        value_key="input_current",
        device_class=SensorDeviceClass.CURRENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=3,
    ),
    HuaweiChargerSensorDescription(
        key="input_power",
        translation_key="input_power",
        value_key="input_power",
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    HuaweiChargerSensorDescription(
        key="input_frequency",
        translation_key="input_frequency",
        value_key="input_frequency",
        device_class=SensorDeviceClass.FREQUENCY,
        native_unit_of_measurement="Hz",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
    ),
    HuaweiChargerSensorDescription(
        key="output_voltage",
        translation_key="output_voltage",
        value_key="output_voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
    ),
    HuaweiChargerSensorDescription(
        key="output_current",
        translation_key="output_current",
        value_key="output_current",
        device_class=SensorDeviceClass.CURRENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=3,
    ),
    HuaweiChargerSensorDescription(
        key="output_power",
        translation_key="output_power",
        value_key="output_power",
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    HuaweiChargerSensorDescription(
        key="temperature_1",
        translation_key="temperature_1",
        value_key="temperature_1",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    HuaweiChargerSensorDescription(
        key="temperature_2",
        translation_key="temperature_2",
        value_key="temperature_2",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    HuaweiChargerSensorDescription(
        key="efficiency",
        translation_key="efficiency",
        value_key="efficiency",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        icon="mdi:percent-circle-outline",
    ),
    HuaweiChargerSensorDescription(
        key="accumulated_charge",
        translation_key="accumulated_charge",
        value_key="accumulated_charge",
        native_unit_of_measurement="Ah",
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=3,
        icon="mdi:battery-high",
    ),
    HuaweiChargerSensorDescription(
        key="accumulated_energy",
        translation_key="accumulated_energy",
        value_key="accumulated_energy",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=1,
    ),
    HuaweiChargerSensorDescription(
        key="firmware_version",
        translation_key="firmware_version",
        value_key="firmware_version",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:memory",
    ),
    HuaweiChargerSensorDescription(
        key="current_point",
        translation_key="current_point",
        value_key="current_point",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        suggested_display_precision=1,
        icon="mdi:percent",
    ),
    HuaweiChargerSensorDescription(
        key="module_number",
        translation_key="module_number",
        value_key="module_number",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    HuaweiChargerSensorDescription(
        key="rssi",
        translation_key="rssi",
        value_key="rssi",
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
        entity_category=EntityCategory.DIAGNOSTIC,
        suggested_display_precision=0,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: HuaweiChargerCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        HuaweiChargerSensor(coordinator, entry, description)
        for description in SENSORS
    )


class HuaweiChargerSensor(
    CoordinatorEntity[HuaweiChargerCoordinator],
    SensorEntity,
):
    entity_description: HuaweiChargerSensorDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: HuaweiChargerCoordinator,
        entry: ConfigEntry,
        description: HuaweiChargerSensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = coordinator.device_info

    @property
    def available(self) -> bool:
        if self.entity_description.key == "connection_state":
            return True
        return self.coordinator.telemetry_available()

    @property
    def native_value(self):
        if self.entity_description.key == "connection_state":
            return self.coordinator.connection_state
        data = self.coordinator.data or {}
        return data.get(self.entity_description.value_key)
