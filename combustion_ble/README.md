# Combustion BLE Thermometer app

This Home Assistant app passively scans BLE advertisements from Combustion
Predictive Thermometers and publishes the readings using MQTT discovery. It
does not pair with the thermometer or write to it.

## Requirements

- Home Assistant OS with Bluetooth available to Home Assistant.
- An MQTT broker configured in Home Assistant (for example, the Mosquitto
  broker app and MQTT integration).
- A probe in BLE range of the Home Assistant host.

## Install locally

1. Copy the `combustion_ble` folder into Home Assistant's `local_apps` folder.
2. In **Settings > Apps**, choose **Install app**, then select **Check for
   updates** if the app is not listed yet.
3. Install the **Combustion BLE Thermometer** app.
4. In its **Configuration** tab, enter the MQTT broker host, port, and
   credentials. The default host is `core-mosquitto`.
5. Start the app and confirm its log says it connected to MQTT and is scanning.

The app publishes retained Home Assistant MQTT discovery messages. For each
probe it detects, Home Assistant creates sensors for Core, Surface, Ambient,
and thermistors T1-T8, plus a Low battery binary sensor. Temperatures are
published in Celsius; Home Assistant applies the configured display unit.

The app decodes the probe's documented 13-byte packed temperature field and
virtual-sensor selection from the Combustion BLE advertisement. It also
recognizes probe data relayed by Combustion MeatNet nodes.

## References

- [Home Assistant: Your first app](https://contributors.home-assistant.io/apps/first-app/)
- [Combustion Inc. BLE specifications](https://github.com/combustion-inc/combustion-documentation)
