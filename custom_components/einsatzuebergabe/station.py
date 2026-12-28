"""What the browser extension has reported last, and whether it still reports."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime
from typing import Any

from aiohttp.web import Request, Response, json_response
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later
from homeassistant.util import dt as dt_util

from .const import DOMAIN, EVENT_STATUS, EVENT_TYPES, PROTOCOL_VERSION, SILENCE_LIMIT

_LOGGER = logging.getLogger(__name__)

type StationConfigEntry = ConfigEntry[Station]


def _is_operation(value: Any) -> bool:
    return (
        isinstance(value, dict)
        and isinstance(value.get("id"), str)
        and isinstance(value.get("vehicles"), list)
        and all(
            isinstance(one, dict) and isinstance(one.get("name"), str) for one in value["vehicles"]
        )
    )


def is_valid(message: Any) -> bool:
    """Whether a message has the parts that the entities rely on."""
    if not isinstance(message, dict) or message.get("version") != PROTOCOL_VERSION:
        return False
    active, status = message.get("active"), message.get("status")
    return (
        message.get("event") in (EVENT_STATUS, *EVENT_TYPES)
        and isinstance(active, list)
        and all(_is_operation(one) for one in active)
        and isinstance(status, dict)
        and isinstance(status.get("faults"), list)
    )


class Station:
    """One browser extension on one monitor PC."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Nothing is known until the first message."""
        self.hass = hass
        # None right after a start: nobody can tell yet.
        self.connected: bool | None = None
        self.received_at: datetime | None = None
        self.active: list[dict[str, Any]] = []
        self.status: dict[str, Any] = {}
        self._listeners: list[Callable[[dict[str, Any] | None], None]] = []
        self._cancel_watch: CALLBACK_TYPE | None = None

    @callback
    def async_listen(self, listener: Callable[[dict[str, Any] | None], None]) -> CALLBACK_TYPE:
        """Call `listener` with every message, and with None once they stay away."""
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    @callback
    def async_start(self) -> None:
        """Start waiting for the next message."""
        self.async_stop()
        self._cancel_watch = async_call_later(self.hass, SILENCE_LIMIT, self._silent)

    @callback
    def async_stop(self) -> None:
        """Stop waiting."""
        if self._cancel_watch:
            self._cancel_watch()
            self._cancel_watch = None

    @callback
    def _silent(self, _now: datetime) -> None:
        self._cancel_watch = None
        self.connected = False
        self._notify(None)

    @callback
    def _notify(self, message: dict[str, Any] | None) -> None:
        for listener in list(self._listeners):
            listener(message)

    async def async_handle_webhook(
        self, hass: HomeAssistant, webhook_id: str, request: Request
    ) -> Response:
        """Take a message and confirm it.

        The answer names this integration, because Home Assistant itself says 200 to every
        webhook address, known or not. Without it the extension sends the message again.
        """
        try:
            message = await request.json()
        except ValueError:
            message = None
        if not is_valid(message):
            _LOGGER.warning("Received a message that this version cannot read")
            return json_response({"integration": DOMAIN, "ok": False}, status=400)
        self.connected = True
        self.received_at = dt_util.utcnow()
        self.active = message["active"]
        self.status = message["status"]
        self.async_start()
        self._notify(message)
        return json_response({"integration": DOMAIN, "ok": True})
