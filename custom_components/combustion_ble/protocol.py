"""Decode Combustion probe manufacturer data from BLE advertisements."""

from __future__ import annotations

from typing import Any

COMPANY_ID = 0x09C7
PRODUCT_PROBE = 1
PRODUCT_REPEATER = 2
TEMPERATURE_COUNT = 8
RAW_TEMPERATURE_BYTES = 13


def decode_temperatures(raw: bytes) -> tuple[float, ...]:
    """Decode eight packed 13-bit temperatures, in T1-to-T8 order."""
    if len(raw) != RAW_TEMPERATURE_BYTES:
        raise ValueError(f"Expected {RAW_TEMPERATURE_BYTES} temperature bytes")

    packed = int.from_bytes(raw, byteorder="little")
    return tuple(
        round(((packed >> (13 * index)) & 0x1FFF) * 0.05 - 20.0, 2)
        for index in range(TEMPERATURE_COUNT)
    )


def parse_probe_advertisement(data: bytes) -> dict[str, Any] | None:
    """Return decoded probe state; ignore unknown products and short packets."""
    if len(data) < 18 or data[0] not in (PRODUCT_PROBE, PRODUCT_REPEATER):
        return None

    serial = int.from_bytes(data[1:5], byteorder="little")
    values: dict[str, Any] = {
        "serial": f"{serial:08X}",
        "battery_low": None,
        "core": None,
        "surface": None,
        "ambient": None,
    }

    mode = data[18] & 0x03 if len(data) > 18 else 0
    temperatures: list[float | None] = list(decode_temperatures(data[5:18]))

    if mode == 1:  # Instant Read only reports a valid value in T1.
        temperatures[1:] = [None] * (TEMPERATURE_COUNT - 1)
    elif mode != 0:
        temperatures = [None] * TEMPERATURE_COUNT

    if mode == 0 and len(data) > 19:
        virtual_sensors = data[19] >> 1
        core_index = virtual_sensors & 0x07
        surface_index = ((virtual_sensors >> 3) & 0x03) + 3
        ambient_index = ((virtual_sensors >> 5) & 0x03) + 4
        if core_index < 6:
            values["core"] = temperatures[core_index]
        values["surface"] = temperatures[surface_index]
        values["ambient"] = temperatures[ambient_index]

    if len(data) > 19:
        values["battery_low"] = bool(data[19] & 1)

    values.update({f"t{index + 1}": value for index, value in enumerate(temperatures)})
    return values


def merge_probe_state(
    previous: dict[str, Any] | None, update: dict[str, Any]
) -> dict[str, Any]:
    """Keep the last known reading when an advertisement omits that value."""
    if previous is None:
        return update
    return {
        key: previous.get(key) if value is None else value
        for key, value in update.items()
    }
