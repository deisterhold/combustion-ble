"""Constants for the Combustion BLE Thermometer integration."""

from homeassistant.const import Platform

DOMAIN = "combustion_ble"
MANUFACTURER = "Combustion Inc."
MODEL = "Predictive Thermometer"
PLATFORMS = (Platform.SENSOR, Platform.BINARY_SENSOR)
ADVERTISEMENT_TIMEOUT = 120
