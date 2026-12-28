"""The integration against a real Home Assistant core, called the way the extension calls it."""

import json
from pathlib import Path

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.einsatzuebergabe.const import DOMAIN, FAULTS, SILENCE_LIMIT
from custom_components.einsatzuebergabe.diagnostics import async_get_config_entry_diagnostics

FOLDER = Path(__file__).parent.parent / "custom_components" / DOMAIN
WEBHOOK_ID = "a" * 64
OPERATION = {
    "id": "7",
    "number": "815",
    "keyword": "F 2",
    "startedAt": "2026-12-28T10:00:00.000Z",
    "rics": ["F TEST 12"],
    "address": "Musterstr. 1, 12345 Musterstadt",
    "vehicles": [],
}
VEHICLE = {"name": "Florian Test 1/46-1", "respondedAt": "2026-12-28T10:04:00.000Z"}
STATUS = {
    "extension": "0.6.0",
    "update": None,
    "sending": True,
    "vehicles": True,
    "monitor": True,
    "realtime": True,
    "app": True,
    "waiting": 0,
    "faults": [],
    "monitorSeenAt": "2026-12-28T10:00:00.000Z",
    "deliveredAt": None,
}


def message(event="status", active=(), status=None, **more):
    return {
        "version": 1,
        "event": event,
        "active": list(active),
        "status": {**STATUS, **(status or {})},
        **more,
    }


@pytest.fixture
async def entry(hass: HomeAssistant):
    entry = MockConfigEntry(domain=DOMAIN, title="Einsatzübergabe", data={"webhook_id": WEBHOOK_ID})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


@pytest.fixture
async def send(hass, entry, hass_client_no_auth):
    client = await hass_client_no_auth()

    async def post(body, webhook_id=WEBHOOK_ID):
        response = await client.post(f"/api/webhook/{webhook_id}", json=body)
        await hass.async_block_till_done()
        text = await response.text()
        return response.status, json.loads(text) if text else None

    return post


def state_of(hass, entry, domain, key):
    entity_id = er.async_get(hass).async_get_entity_id(domain, DOMAIN, f"{entry.entry_id}_{key}")
    assert entity_id, key
    return hass.states.get(entity_id)


async def test_setup_shows_the_address_and_shows_it_again(hass: HomeAssistant):
    assert await async_setup_component(hass, "webhook", {})
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    url = flow["description_placeholders"]["url"]
    done = await hass.config_entries.flow.async_configure(flow["flow_id"], {})
    assert done["type"] == "create_entry"
    assert url.endswith(f"/api/webhook/{done['data']['webhook_id']}")
    again = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "reconfigure", "entry_id": done["result"].entry_id}
    )
    assert again["description_placeholders"]["url"] == url
    closed = await hass.config_entries.flow.async_configure(again["flow_id"], {})
    assert (closed["type"], closed["reason"]) == ("abort", "shown")
    assert done["result"].state is config_entries.ConfigEntryState.LOADED


async def test_an_alarm_its_vehicle_and_its_end(hass, entry, send):
    assert await send(message()) == (200, {"integration": DOMAIN, "ok": True})
    assert state_of(hass, entry, "binary_sensor", "running").state == "off"
    assert state_of(hass, entry, "sensor", "keyword").state == "unknown"

    await send(message("alarm", [OPERATION], operation=OPERATION))
    assert state_of(hass, entry, "binary_sensor", "running").state == "on"
    assert state_of(hass, entry, "sensor", "keyword").state == "F 2"
    event = state_of(hass, entry, "event", "operation")
    assert event.attributes["event_type"] == "alarm"
    assert event.attributes["address"].startswith("Musterstr")

    left = {**OPERATION, "vehicles": [VEHICLE]}
    await send(message("vehicle", [left], operation=left, vehicle=VEHICLE))
    event = state_of(hass, entry, "event", "operation")
    assert (event.attributes["event_type"], event.attributes["vehicle"]) == (
        "vehicle",
        VEHICLE["name"],
    )
    assert state_of(hass, entry, "sensor", "responding").state == "1"

    # A report without news leaves the last event alone, or it would trigger again.
    await send(message("status", [left]))
    assert state_of(hass, entry, "event", "operation").state == event.state

    await send(message("end", [], operation=left, reason="ended"))
    assert state_of(hass, entry, "event", "operation").attributes["reason"] == "ended"
    assert state_of(hass, entry, "binary_sensor", "running").state == "off"


async def test_it_notices_that_the_monitor_pc_is_off(hass, entry, send):
    connection = lambda: state_of(hass, entry, "binary_sensor", "connection").state  # noqa: E731
    assert connection() == "unknown"
    await send(message("alarm", [OPERATION], operation=OPERATION))
    assert connection() == "on"
    async_fire_time_changed(hass, dt_util.utcnow() + SILENCE_LIMIT * 1.1)
    await hass.async_block_till_done()
    assert connection() == "off"
    assert state_of(hass, entry, "binary_sensor", "running").state == "unavailable"
    assert state_of(hass, entry, "event", "operation").state != "unavailable"
    assert state_of(hass, entry, "sensor", "last_message").state != "unknown"
    await send(message())
    assert connection() == "on"


async def test_silence_from_the_start_is_noticed_as_well(hass, entry):
    async_fire_time_changed(hass, dt_util.utcnow() + SILENCE_LIMIT * 1.1)
    await hass.async_block_till_done()
    assert state_of(hass, entry, "binary_sensor", "connection").state == "off"


async def test_it_tells_what_is_wrong(hass, entry, send):
    assert (await send(message()))[0] == 200
    assert state_of(hass, entry, "sensor", "fault").state == "none"
    await send(
        message(
            status={
                "faults": ["silent", "app"],
                "monitor": False,
                "realtime": None,
                "app": False,
                "waiting": 2,
                "update": "0.7.0",
            }
        )  # noqa: E501
    )
    states = {
        key: state_of(hass, entry, "binary_sensor", key).state
        for key in ("problem", "monitor", "realtime", "app", "update", "sending")
    }
    assert states == {
        "problem": "on",
        "monitor": "off",
        "realtime": "unknown",
        "app": "off",
        "update": "on",
        "sending": "on",
    }
    assert state_of(hass, entry, "sensor", "fault").state == "silent"
    assert state_of(hass, entry, "sensor", "waiting").state == "2"
    await send(message(status={"faults": ["something new"]}))
    assert state_of(hass, entry, "sensor", "fault").state == "other"


@pytest.mark.parametrize(
    "body",
    [
        None,
        [],
        {},
        {**message(), "version": 2},
        message("gong"),
        message(active=[{"id": "7"}]),
        message(active=["x"]),
        {**message(), "status": None},
    ],
)
async def test_what_it_cannot_read_is_refused_and_changes_nothing(hass, entry, send, body):
    assert await send(body) == (400, {"integration": DOMAIN, "ok": False})
    assert state_of(hass, entry, "binary_sensor", "connection").state == "unknown"


async def test_an_unknown_address_is_not_confirmed(hass, entry, send):
    """Home Assistant says 200 to it; the extension tells the difference by the missing answer."""
    assert await send(message(), "b" * 64) == (200, None)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert await send(message()) == (200, None)


async def test_diagnostics_hold_no_operation_and_no_address(hass, entry, send):
    await send(message("alarm", [OPERATION], operation=OPERATION))
    text = json.dumps(await async_get_config_entry_diagnostics(hass, entry))
    for private in (WEBHOOK_ID, "Musterstr", "815", "F 2"):
        assert private not in text


def test_both_languages_name_the_same_things():
    def paths(value, at=""):
        if not isinstance(value, dict):
            return {at}
        return {path for key, one in value.items() for path in paths(one, f"{at}/{key}")}

    de, en = (
        json.loads((FOLDER / "translations" / f"{language}.json").read_text())
        for language in ("de", "en")
    )
    assert paths(de) == paths(en)
    assert set(de["entity"]["sensor"]["fault"]["state"]) == set(FAULTS)
