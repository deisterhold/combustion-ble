"""Tests for Combustion BLE advertisement decoding."""

import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "custom_components" / "combustion_ble"))

from protocol import decode_temperatures, merge_probe_state, parse_probe_advertisement


def pack_temperatures(*readings: int) -> bytes:
    """Pack eight raw temperatures into the advertisement format."""
    packed = sum(reading << (13 * index) for index, reading in enumerate(readings))
    return packed.to_bytes(13, byteorder="little")


class DecodeTemperaturesTests(unittest.TestCase):
    """Tests for packed temperature decoding."""

    def test_decodes_all_eight_little_endian_readings(self) -> None:
        """Decode all readings in T1-to-T8 order."""
        raw = pack_temperatures(400, 800, 1200, 1600, 2000, 2400, 2800, 3200)

        self.assertEqual(
            decode_temperatures(raw),
            (0.0, 20.0, 40.0, 60.0, 80.0, 100.0, 120.0, 140.0),
        )

    def test_rejects_temperature_data_with_wrong_length(self) -> None:
        """Reject data that is not exactly 13 bytes."""
        with self.assertRaises(ValueError):
            decode_temperatures(b"\x00" * 12)


class ParseProbeAdvertisementTests(unittest.TestCase):
    """Tests for full advertisement parsing."""

    def test_maps_virtual_sensors_and_battery_flag(self) -> None:
        """Map virtual sensor indexes and the battery status bit."""
        status = 1 | (2 << 1) | (1 << 4) | (2 << 6)
        packet = bytes([1]) + (0x1234ABCD).to_bytes(4, "little")
        packet += pack_temperatures(400, 800, 1200, 1600, 2000, 2400, 2800, 3200)
        packet += bytes([0, status, 0, 0, 0])

        result = parse_probe_advertisement(packet)

        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(result["serial"], "1234ABCD")
        self.assertTrue(result["battery_low"])
        self.assertEqual(result["core"], 40.0)
        self.assertEqual(result["surface"], 80.0)
        self.assertEqual(result["ambient"], 120.0)

    def test_instant_read_only_exposes_t1(self) -> None:
        """Only report T1 for an Instant Read advertisement."""
        packet = bytes([1]) + bytes(4) + pack_temperatures(900, 0, 0, 0, 0, 0, 0, 0)
        packet += bytes([1])

        result = parse_probe_advertisement(packet)

        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(result["t1"], 25.0)
        self.assertTrue(all(result[f"t{index}"] is None for index in range(2, 9)))

    def test_instant_read_preserves_previous_measurements(self) -> None:
        """A capture without a reading must not clear the last valid value."""
        serial = (0x1234ABCD).to_bytes(4, "little")
        regular_packet = bytes([1]) + serial
        regular_packet += pack_temperatures(400, 800, 1200, 1600, 2000, 2400, 2800, 3200)
        regular_packet += bytes([0, 1 | (2 << 1) | (1 << 4) | (2 << 6)])
        instant_packet = bytes([1]) + serial
        instant_packet += pack_temperatures(500, 0, 0, 0, 0, 0, 0, 0)
        instant_packet += bytes([1])

        previous = parse_probe_advertisement(regular_packet)
        update = parse_probe_advertisement(instant_packet)
        assert previous is not None
        assert update is not None
        previous.pop("serial")
        update.pop("serial")

        merged = merge_probe_state(previous, update)

        self.assertEqual(merged["core"], 40.0)
        self.assertEqual(merged["surface"], 80.0)
        self.assertEqual(merged["ambient"], 120.0)
        self.assertEqual(merged["t1"], 5.0)
        self.assertEqual(merged["t2"], 20.0)
        self.assertTrue(merged["battery_low"])

    def test_ignores_unknown_products_and_truncated_packets(self) -> None:
        """Ignore unsupported product identifiers and short packets."""
        self.assertIsNone(parse_probe_advertisement(bytes([3]) + bytes(22)))
        self.assertIsNone(parse_probe_advertisement(bytes([1]) + bytes(16)))


if __name__ == "__main__":
    unittest.main()
