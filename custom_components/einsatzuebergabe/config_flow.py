"""Setup: shows the address that has to be entered in the browser extension."""

from __future__ import annotations

import secrets
from typing import Any

from homeassistant.components import webhook
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_WEBHOOK_ID
from homeassistant.core import HomeAssistant
from homeassistant.helpers.network import NoURLAvailableError

from .const import DOMAIN, NAME


def webhook_url(hass: HomeAssistant, webhook_id: str) -> str:
    """The address within the own network; from outside the webhook takes nothing."""
    try:
        return webhook.async_generate_url(
            hass, webhook_id, allow_external=False, prefer_external=False
        )
    except NoURLAvailableError:
        return f"http://homeassistant.local:8123{webhook.async_generate_path(webhook_id)}"


class EinsatzuebergabeConfigFlow(ConfigFlow, domain=DOMAIN):
    """Create the address, or show it again."""

    VERSION = 1

    def __init__(self) -> None:
        """Choose the address first, so that the form can show it."""
        # As hard to guess as Home Assistant's own, but short enough to be seen and copied whole.
        self._webhook_id = secrets.token_urlsafe(16)

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show the address of a new monitor PC."""
        if user_input is None:
            return self._show("user", self._webhook_id)
        return self.async_create_entry(title=NAME, data={CONF_WEBHOOK_ID: self._webhook_id})

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the address of an existing one again."""
        if user_input is None:
            entry = self._get_reconfigure_entry()
            return self._show("reconfigure", entry.data[CONF_WEBHOOK_ID])
        return self.async_abort(reason="shown")

    def _show(self, step_id: str, webhook_id: str) -> ConfigFlowResult:
        return self.async_show_form(
            step_id=step_id,
            description_placeholders={"url": webhook_url(self.hass, webhook_id)},
        )
