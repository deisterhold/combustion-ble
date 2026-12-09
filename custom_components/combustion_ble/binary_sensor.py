"""Binary sensors for Combustion BLE Thermometer."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER, MODEL
from .coordinator import CombustionBleCoordinator

LOW_BATTERY_DESCRIPTION = BinarySensorEntityDescription(
    key="battery_low",
    translation_key="low_battery",
    device_class=BinarySensorDeviceClass.BATTERY,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the probe low-battery sensors."""
    coordinator: CombustionBleCoordinator = entry.runtime_data
    added: set[str] = set()

    @callback
    def add_new_probes() -> None:
        new_entities = [
            CombustionLowBatterySensor(coordinator, serial)
            for serial in coordinator.data
            if serial not in added
        ]
        if new_entities:
            added.update(entity.serial for entity in new_entities)
            async_add_entities(new_entities)

    entry.async_on_unload(coordinator.async_add_listener(add_new_probes))
    add_new_probes()


class CombustionLowBatterySensor(
    CoordinatorEntity[CombustionBleCoordinator], BinarySensorEntity
):
    """A low-battery sensor for one probe."""

    entity_description = LOW_BATTERY_DESCRIPTION

    def __init__(self, coordinator: CombustionBleCoordinator, serial: str) -> None:
        """Initialize the low-battery sensor."""
        super().__init__(coordinator, context=serial)
        self.serial = serial
        self._attr_has_entity_name = True
        self._attr_unique_id = f"{serial.lower()}_low_battery"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, serial.lower())},
            manufacturer=MANUFACTURER,
            model=MODEL,
            name=f"Combustion Probe {serial}",
        )

    @property
    def is_on(self) -> bool | None:
        """Return whether the probe reports a low battery."""
        return self.coordinator.data[self.serial]["battery_low"]

    @property
    def available(self) -> bool:
        """Return whether this probe has recently advertised."""
        return self.coordinator.is_probe_available(self.serial)
