"""Alarm, vehicles leaving, changes and the end, for automations to wait for."""

from __future__ import annotations

from typing import Any

from homeassistant.components.event import EventEntity, EventEntityDescription
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import EVENT_TYPES
from .entity import StationEntity
from .station import StationConfigEntry

PARALLEL_UPDATES = 0

DESCRIPTION = EventEntityDescription(
    key="operation", translation_key="operation", event_types=EVENT_TYPES
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: StationConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the entity of a monitor PC."""
    async_add_entities([OperationEvent(entry, DESCRIPTION)])


class OperationEvent(StationEntity, EventEntity):
    """The last thing that happened."""

    _unrecorded_attributes = frozenset({"address"})

    @property
    def available(self) -> bool:
        """A return from "unavailable" would look like an event to a state trigger."""
        return True

    @callback
    def _received(self, message: dict[str, Any] | None) -> None:
        if message is None or message["event"] not in EVENT_TYPES:
            return
        operation = message.get("operation") or {}
        vehicle = message.get("vehicle") or {}
        self._trigger_event(
            message["event"],
            {
                "operation_id": operation.get("id"),
                "number": operation.get("number"),
                "keyword": operation.get("keyword"),
                "started_at": operation.get("startedAt"),
                "address": operation.get("address"),
                "rics": operation.get("rics") or [],
                "vehicles": [one["name"] for one in operation.get("vehicles") or []],
                "vehicle": vehicle.get("name"),
                "reason": message.get("reason"),
            },
        )
        self.async_write_ha_state()
