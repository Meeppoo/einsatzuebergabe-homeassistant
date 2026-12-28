"""What all entities of a monitor PC have in common."""

from __future__ import annotations

from typing import Any

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity, EntityDescription

from .const import DOMAIN
from .station import StationConfigEntry


class StationEntity(Entity):
    """An entity that changes with the messages of the extension."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry: StationConfigEntry, description: EntityDescription) -> None:
        """Belong to the monitor PC of `entry`."""
        self.entity_description = description
        self.station = entry.runtime_data
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Einsatzdokumentation",
            model="Browser-Extension",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def available(self) -> bool:
        """An old state must not pass for the current one."""
        return self.station.connected is True

    async def async_added_to_hass(self) -> None:
        """Follow the messages."""
        await super().async_added_to_hass()
        self.async_on_remove(self.station.async_listen(self._received))

    @callback
    def _received(self, message: dict[str, Any] | None) -> None:
        self.async_write_ha_state()
