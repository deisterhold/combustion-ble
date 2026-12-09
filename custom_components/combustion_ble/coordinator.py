"""Bluetooth advertisement coordinator."""

from __future__ import annotations

import logging
import time
from datetime import timedelta
from typing import Any

from homeassistant.components.bluetooth import (
    BluetoothCallbackMatcher,
    BluetoothScanningMode,
    async_register_callback,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import ADVERTISEMENT_TIMEOUT, DOMAIN
from .protocol import COMPANY_ID, merge_probe_state, parse_probe_advertisement

LOGGER = logging.getLogger(__name__)


class CombustionBleCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Track data received from nearby Combustion probes."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=30),
        )
        self.data: dict[str, dict[str, Any]] = {}
        self.last_seen: dict[str, float] = {}
        self._unsub: Any = None

    async def async_start(self) -> None:
        """Start listening for probe advertisements."""
        self._unsub = async_register_callback(
            self.hass,
            self._async_handle_advertisement,
            BluetoothCallbackMatcher(manufacturer_id=COMPANY_ID),
            BluetoothScanningMode.PASSIVE,
        )
        await self.async_config_entry_first_refresh()

    def stop(self) -> None:
        """Stop listening for probe advertisements."""
        if self._unsub is not None:
            self._unsub()
            self._unsub = None

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        """Refresh entity availability from the latest advertisement times."""
        return self.data

    @callback
    def _async_handle_advertisement(self, service_info: Any, _change: Any) -> None:
        """Decode a probe advertisement and update its state."""
        raw = service_info.manufacturer_data.get(COMPANY_ID)
        if raw is None:
            return

        state = parse_probe_advertisement(bytes(raw))
        if state is None:
            return

        serial = state.pop("serial")
        if serial not in self.data:
            LOGGER.info("Discovered Combustion probe %s", serial)
        self.data[serial] = merge_probe_state(self.data.get(serial), state)
        self.last_seen[serial] = time.monotonic()
        self.async_set_updated_data(self.data)

    def is_probe_available(self, serial: str) -> bool:
        """Return whether a recent advertisement has been received."""
        seen = self.last_seen.get(serial)
        return seen is not None and time.monotonic() - seen <= ADVERTISEMENT_TIMEOUT
