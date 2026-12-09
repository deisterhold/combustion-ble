"""BLE-to-MQTT bridge for Combustion Predictive Thermometers."""

from __future__ import annotations

import asyncio
import json
import logging
import threading
import time
from pathlib import Path
from typing import Any, Callable

import paho.mqtt.client as mqtt
from bleak import BleakScanner

from protocol import COMPANY_ID, parse_probe_advertisement

LOGGER = logging.getLogger("combustion_ble")
OPTIONS_PATH = Path("/data/options.json")
DISCOVERY_PREFIX = "homeassistant"
TEMPERATURE_ENTITIES = (
    ("core", "Core"),
    ("surface", "Surface"),
    ("ambient", "Ambient"),
    *((f"t{index}", f"T{index}") for index in range(1, 9)),
)


def read_options() -> dict[str, Any]:
    """Load app options and reject invalid MQTT topic prefixes."""
    try:
        options = json.loads(OPTIONS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as err:
        raise RuntimeError(f"Could not read app options at {OPTIONS_PATH}: {err}") from err

    prefix = options["topic_prefix"].strip("/")
    if not prefix or any(part in prefix for part in ("+", "#")):
        raise RuntimeError("topic_prefix must be non-empty and cannot contain MQTT wildcards")
    options["topic_prefix"] = prefix
    return options


def discovery_config(serial: str, field: str, label: str, state_topic: str) -> dict[str, Any]:
    return {
        "name": label,
        "unique_id": f"combustion_{serial.lower()}_{field}",
        "state_topic": state_topic,
        "value_template": (
            f"{{{{ value_json.{field} if value_json.{field} is not none else '' }}}}"
        ),
        "device_class": "temperature",
        "state_class": "measurement",
        "unit_of_measurement": "°C",
        "expire_after": 120,
        "device": {
            "identifiers": [f"combustion_probe_{serial.lower()}"],
            "manufacturer": "Combustion Inc.",
            "model": "Predictive Thermometer",
            "name": f"Combustion Probe {serial}",
        },
    }


def configure_mqtt(
    client: mqtt.Client, topic_prefix: str
) -> tuple[dict[str, str], Callable[[str], None], Any]:
    """Publish retained MQTT discovery configs for each newly seen probe."""
    discoveries: dict[str, str] = {}
    discovery_lock = threading.Lock()

    def publish_probe(serial: str) -> None:
        state_topic = f"{topic_prefix}/{serial}/state"
        device_discovery: dict[str, str] = {}
        for field, label in TEMPERATURE_ENTITIES:
            topic = f"{DISCOVERY_PREFIX}/sensor/combustion_{serial.lower()}/{field}/config"
            payload = json.dumps(discovery_config(serial, field, label, state_topic))
            device_discovery[topic] = payload
            result = client.publish(topic, payload, qos=1, retain=True)
            if result.rc != mqtt.MQTT_ERR_SUCCESS:
                LOGGER.warning("Could not publish discovery for %s (%s)", serial, label)

        battery_topic = (
            f"{DISCOVERY_PREFIX}/binary_sensor/combustion_{serial.lower()}/low_battery/config"
        )
        battery_payload = {
            "name": "Low battery",
            "unique_id": f"combustion_{serial.lower()}_low_battery",
            "state_topic": state_topic,
            "payload_on": "ON",
            "payload_off": "OFF",
            "device_class": "battery",
            "expire_after": 120,
            "value_template": (
                "{{ 'ON' if value_json.battery_low is sameas true "
                "else 'OFF' if value_json.battery_low is sameas false else '' }}"
            ),
            "device": {
                "identifiers": [f"combustion_probe_{serial.lower()}"],
                "manufacturer": "Combustion Inc.",
                "model": "Predictive Thermometer",
                "name": f"Combustion Probe {serial}",
            },
        }
        battery_payload_json = json.dumps(battery_payload)
        device_discovery[battery_topic] = battery_payload_json
        result = client.publish(battery_topic, battery_payload_json, qos=1, retain=True)
        if result.rc != mqtt.MQTT_ERR_SUCCESS:
            LOGGER.warning("Could not publish low-battery discovery for %s", serial)
        with discovery_lock:
            discoveries.update(device_discovery)

    return discoveries, publish_probe, discovery_lock


async def run_scanner(
    client: mqtt.Client, mqtt_host: str, mqtt_port: int, topic_prefix: str
) -> None:
    discoveries, publish_probe, discovery_lock = configure_mqtt(client, topic_prefix)
    discovered: set[str] = set()

    def on_connect(
        mqtt_client: mqtt.Client,
        _userdata: Any,
        _connect_flags: Any,
        reason_code: Any,
        _properties: Any,
    ) -> None:
        if reason_code.is_failure:
            LOGGER.error("MQTT connection failed: %s", reason_code)
            return
        LOGGER.info("Connected to MQTT broker")
        with discovery_lock:
            pending_discoveries = tuple(discoveries.items())
        for topic, payload in pending_discoveries:
            mqtt_client.publish(topic, payload, qos=1, retain=True)

    client.on_connect = on_connect
    client.reconnect_delay_set(min_delay=1, max_delay=30)

    def on_advertisement(_device: Any, advertisement: Any) -> None:
        raw = advertisement.manufacturer_data.get(COMPANY_ID)
        if raw is None:
            return
        state = parse_probe_advertisement(bytes(raw))
        if state is None:
            return

        serial = state.pop("serial")
        if serial not in discovered:
            publish_probe(serial)
            discovered.add(serial)
            LOGGER.info("Discovered Combustion probe %s", serial)

        result = client.publish(
            f"{topic_prefix}/{serial}/state",
            json.dumps(state, separators=(",", ":")),
            qos=0,
            retain=True,
        )
        if result.rc != mqtt.MQTT_ERR_SUCCESS:
            LOGGER.warning("Could not publish temperature update for %s", serial)

    try:
        client.connect(mqtt_host, mqtt_port, keepalive=60)
    except (OSError, mqtt.MQTTException) as err:
        raise RuntimeError(f"Could not connect to MQTT broker {mqtt_host}:{mqtt_port}: {err}") from err
    client.loop_start()

    deadline = time.monotonic() + 30
    while not client.is_connected() and time.monotonic() < deadline:
        await asyncio.sleep(0.1)
    if not client.is_connected():
        client.loop_stop()
        raise RuntimeError("Timed out waiting for the MQTT broker connection")

    try:
        async with BleakScanner(detection_callback=on_advertisement):
            LOGGER.info("Scanning for Combustion BLE thermometers")
            await asyncio.Event().wait()
    finally:
        client.disconnect()
        client.loop_stop()


async def main() -> None:
    options = read_options()
    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id="combustion-ble-thermometer",
    )
    username = options["mqtt_username"]
    password = options["mqtt_password"]
    if username:
        client.username_pw_set(username, password or None)

    await run_scanner(
        client,
        options["mqtt_host"],
        options["mqtt_port"],
        options["topic_prefix"],
    )


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        LOGGER.info("Shutting down")
