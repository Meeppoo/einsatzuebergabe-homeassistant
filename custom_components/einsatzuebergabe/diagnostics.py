"""What may be attached to a report of a problem: no operation, no address of the webhook."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .station import StationConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: StationConfigEntry
) -> dict[str, Any]:
    """Return the state of the extension."""
    station = entry.runtime_data
    return {
        "connected": station.connected,
        "received_at": station.received_at.isoformat() if station.received_at else None,
        "running_operations": len(station.active),
        "status": station.status,
    }
