"""Temperature sensors for Combustion BLE Thermometer."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorEntity,
    SensorDeviceClass,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER, MODEL
from .coordinator import CombustionBleCoordinator


@dataclass(frozen=True, kw_only=True)
class CombustionSensorDescription(SensorEntityDescription):
    """Describe a Combustion probe temperature sensor."""


SENSOR_DESCRIPTIONS = tuple(
    CombustionSensorDescription(
        key=field,
        translation_key=field,
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
    )
    for field in ("core", "surface", "ambient", *(f"t{index}" for index in range(1, 9)))
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the probe temperature sensors."""
    coordinator: CombustionBleCoordinator = entry.runtime_data
    added: set[str] = set()

    @callback
    def add_new_probes() -> None:
        new_entities = [
            CombustionTemperatureSensor(coordinator, serial, description)
            for serial in coordinator.data
            if serial not in added
            for description in SENSOR_DESCRIPTIONS
        ]
        if new_entities:
            added.update(entity.serial for entity in new_entities)
            async_add_entities(new_entities)

    entry.async_on_unload(coordinator.async_add_listener(add_new_probes))
    add_new_probes()


class CombustionTemperatureSensor(
    CoordinatorEntity[CombustionBleCoordinator], SensorEntity
):
    """A temperature sensor for one probe field."""

    entity_description: CombustionSensorDescription

    def __init__(
        self,
        coordinator: CombustionBleCoordinator,
        serial: str,
        description: CombustionSensorDescription,
    ) -> None:
        """Initialize the temperature sensor."""
        super().__init__(coordinator, context=serial)
        self.serial = serial
        self.entity_description = description
        self._attr_has_entity_name = True
        self._attr_unique_id = f"{serial.lower()}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, serial.lower())},
            manufacturer=MANUFACTURER,
            model=MODEL,
            name=f"Combustion Probe {serial}",
        )

    @property
    def native_value(self) -> float | None:
        """Return the most recently received temperature."""
        return self.coordinator.data[self.serial][self.entity_description.key]

    @property
    def available(self) -> bool:
        """Return whether this probe has recently advertised."""
        return self.coordinator.is_probe_available(self.serial)
