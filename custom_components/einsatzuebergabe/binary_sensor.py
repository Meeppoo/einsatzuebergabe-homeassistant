"""Whether an operation is running, and whether everything in between works."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import StationEntity
from .station import Station, StationConfigEntry

PARALLEL_UPDATES = 0


def _flag(key: str) -> Callable[[Station], bool | None]:
    """What the extension says about itself; None where it cannot tell."""

    def read(station: Station) -> bool | None:
        value: Any = station.status.get(key)
        return value if isinstance(value, bool) else None

    return read


@dataclass(frozen=True, kw_only=True)
class StationBinarySensorDescription(BinarySensorEntityDescription):
    """A yes or no taken from the last message."""

    value: Callable[[Station], bool | None]


CONNECTION = BinarySensorEntityDescription(
    key="connection",
    translation_key="connection",
    device_class=BinarySensorDeviceClass.CONNECTIVITY,
)

DESCRIPTIONS = (
    StationBinarySensorDescription(
        key="running",
        translation_key="running",
        value=lambda station: bool(station.active),
    ),
    StationBinarySensorDescription(
        key="problem",
        translation_key="problem",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value=lambda station: bool(station.status["faults"]),
    ),
    StationBinarySensorDescription(
        key="monitor",
        translation_key="monitor",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=_flag("monitor"),
    ),
    StationBinarySensorDescription(
        key="realtime",
        translation_key="realtime",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=_flag("realtime"),
    ),
    StationBinarySensorDescription(
        key="app",
        translation_key="app",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=_flag("app"),
    ),
    StationBinarySensorDescription(
        key="update",
        translation_key="update",
        device_class=BinarySensorDeviceClass.UPDATE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda station: bool(station.status.get("update")),
    ),
    StationBinarySensorDescription(
        key="sending",
        translation_key="sending",
        entity_category=EntityCategory.DIAGNOSTIC,
        value=_flag("sending"),
    ),
    StationBinarySensorDescription(
        key="vehicles",
        translation_key="assigning",
        entity_category=EntityCategory.DIAGNOSTIC,
        value=_flag("vehicles"),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: StationConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the entities of a monitor PC."""
    async_add_entities(
        [
            ConnectionSensor(entry, CONNECTION),
            *(StationBinarySensor(entry, description) for description in DESCRIPTIONS),
        ]
    )


class StationBinarySensor(StationEntity, BinarySensorEntity):
    """A yes or no taken from the last message."""

    entity_description: StationBinarySensorDescription

    @property
    def is_on(self) -> bool | None:
        """Return the value."""
        return self.entity_description.value(self.station)


class ConnectionSensor(StationEntity, BinarySensorEntity):
    """Off once the extension has been silent for too long, whatever the reason."""

    @property
    def available(self) -> bool:
        """Its whole purpose is to say that nothing comes any more."""
        return True

    @property
    def is_on(self) -> bool | None:
        """Unknown after a start, until a message arrives or is overdue."""
        return self.station.connected
