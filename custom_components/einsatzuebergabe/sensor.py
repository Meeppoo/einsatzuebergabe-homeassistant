"""The running operation, and the figures behind the state of the extension."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import FAULT_NONE, FAULT_OTHER, FAULTS
from .entity import StationEntity
from .station import Station, StationConfigEntry

PARALLEL_UPDATES = 0

# The longest state that Home Assistant accepts.
STATE_LIMIT = 255


def _time(value: Any) -> datetime | None:
    return dt_util.parse_datetime(value) if isinstance(value, str) else None


def _keyword(station: Station) -> str | None:
    """The one that began last, as the extension sorts them."""
    if not station.active:
        return None
    return str(station.active[-1].get("keyword") or "?")[:STATE_LIMIT]


def _operation(station: Station) -> dict[str, Any]:
    if not station.active:
        return {}
    latest = station.active[-1]
    return {
        "number": latest.get("number"),
        "started_at": latest.get("startedAt"),
        "address": latest.get("address"),
        "vehicles": [vehicle["name"] for vehicle in latest["vehicles"]],
        "operations": station.active,
    }


def _fault(station: Station) -> str:
    """The first one; an unknown one comes from a newer extension."""
    faults = station.status["faults"]
    if not faults:
        return FAULT_NONE
    return faults[0] if faults[0] in FAULTS else FAULT_OTHER


def _count(value: Any) -> int | None:
    return value if isinstance(value, int) else None


@dataclass(frozen=True, kw_only=True)
class StationSensorDescription(SensorEntityDescription):
    """A value taken from the last message."""

    value: Callable[[Station], str | int | datetime | None]
    attributes: Callable[[Station], dict[str, Any]] | None = None


DESCRIPTIONS = (
    StationSensorDescription(
        key="keyword",
        translation_key="keyword",
        value=_keyword,
        attributes=_operation,
    ),
    StationSensorDescription(
        key="responding",
        translation_key="responding",
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda station: sum(len(one["vehicles"]) for one in station.active),
    ),
    StationSensorDescription(
        key="fault",
        translation_key="fault",
        device_class=SensorDeviceClass.ENUM,
        options=FAULTS,
        value=_fault,
        attributes=lambda station: {"faults": station.status["faults"]},
    ),
    StationSensorDescription(
        key="waiting",
        translation_key="waiting",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda station: _count(station.status.get("waiting")),
    ),
    StationSensorDescription(
        key="monitor_seen",
        translation_key="monitor_seen",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda station: _time(station.status.get("monitorSeenAt")),
    ),
    StationSensorDescription(
        key="delivered",
        translation_key="delivered",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda station: _time(station.status.get("deliveredAt")),
    ),
    StationSensorDescription(
        key="version",
        translation_key="version",
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda station: str(station.status.get("extension") or "?")[:STATE_LIMIT],
    ),
)

LAST_MESSAGE = SensorEntityDescription(
    key="last_message",
    translation_key="last_message",
    device_class=SensorDeviceClass.TIMESTAMP,
    entity_category=EntityCategory.DIAGNOSTIC,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: StationConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the entities of a monitor PC."""
    async_add_entities(
        [
            LastMessageSensor(entry, LAST_MESSAGE),
            *(StationSensor(entry, description) for description in DESCRIPTIONS),
        ]
    )


class StationSensor(StationEntity, SensorEntity):
    """A value taken from the last message."""

    entity_description: StationSensorDescription
    # The history must not keep where the fire brigade has been.
    _unrecorded_attributes = frozenset({"address", "operations"})

    @property
    def native_value(self) -> str | int | datetime | None:
        """Return the value."""
        return self.entity_description.value(self.station)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the details."""
        read = self.entity_description.attributes
        return read(self.station) if read else None


class LastMessageSensor(StationEntity, SensorEntity):
    """When the extension reported last; keeps saying so after it went silent."""

    @property
    def available(self) -> bool:
        """The last time stays true."""
        return True

    @property
    def native_value(self) -> datetime | None:
        """Return the time."""
        return self.station.received_at
