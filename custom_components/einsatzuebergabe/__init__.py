"""Receives what the browser extension Einsatzübergabe reports from the monitor PC."""

from __future__ import annotations

from aiohttp.hdrs import METH_POST
from homeassistant.components import webhook
from homeassistant.const import CONF_WEBHOOK_ID, Platform
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .station import Station, StationConfigEntry

PLATFORMS = [Platform.BINARY_SENSOR, Platform.EVENT, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: StationConfigEntry) -> bool:
    """Set up one monitor PC."""
    station = entry.runtime_data = Station(hass)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    # After the entities: an alarm must not arrive before something can pass it on.
    webhook.async_register(
        hass,
        DOMAIN,
        entry.title,
        entry.data[CONF_WEBHOOK_ID],
        station.async_handle_webhook,
        local_only=True,
        allowed_methods=[METH_POST],
    )
    station.async_start()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: StationConfigEntry) -> bool:
    """Stop listening."""
    webhook.async_unregister(hass, entry.data[CONF_WEBHOOK_ID])
    entry.runtime_data.async_stop()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
