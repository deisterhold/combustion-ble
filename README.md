# Combustion BLE Thermometer

Home Assistant integration for Combustion Predictive Thermometers. It listens
for their BLE advertisements through Home Assistant's Bluetooth integration;
it does not pair with or write to a thermometer. Each probe is added as a
device with Core, Surface, Ambient, T1-T8 temperature sensors and a Low battery
binary sensor.

Temperatures are reported in Celsius internally. Home Assistant converts them
to the configured display unit.

<!-- ha-marketplace:exclude-start -->
## Installation

Install this repository through the Home Assistant Marketplace or HACS:

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=deisterhold&repository=combustion-ble&category=integration)

Alternatively, copy `custom_components/combustion_ble` into the `custom_components`
directory in your Home Assistant configuration.

After installation, add **Combustion BLE Thermometer** from **Settings >
Devices & services > Add integration**:

[![Open your Home Assistant instance and start setting up this integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=combustion_ble)
<!-- ha-marketplace:exclude-end -->

## Requirements

- Home Assistant's Bluetooth integration and a Bluetooth adapter or proxy
  within range of the probes.
- Combustion Predictive Thermometers advertising over Bluetooth LE.

## Sensors

Each detected probe creates temperature sensors for Core, Surface, Ambient,
and thermistors T1-T8, plus a Low battery binary sensor. Values become
unavailable when no advertisement has been received for two minutes.

The integration decodes the probe's documented 13-byte packed temperature
field and virtual-sensor selection. It also recognizes probe data relayed by
Combustion MeatNet nodes.

## References

- [Combustion Inc. BLE specifications](https://github.com/combustion-inc/combustion-documentation)
