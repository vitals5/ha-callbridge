"""Profile actions stay on the server and require a current recipient."""

import asyncio
from unittest.mock import AsyncMock, Mock

import pytest
import voluptuous as vol

from custom_components.callbridge.profiles import PROFILE, START, initial
from custom_components.callbridge.runtime import Bridge, message

EXECUTE = {
    "service": "script.turn_on",
    "entity_id": "script.chime",
    "data": {"variables": {"mode": "quiet"}},
}
BUTTON = {"id": "chime", "label": "Ring", "execute": EXECUTE}


@pytest.fixture
def bridge():
    data = initial()
    data["profiles"]["intercom"] = PROFILE({"camera_entity": "camera.entry", "actions": [BUTTON]})
    b = Bridge(Mock(), Mock(), data)
    b.changed = Mock()
    b.send = Mock()
    b.hass.async_create_task = asyncio.create_task
    b.hass.services.async_call = AsyncMock()
    for key in ("A", "B", "C"):
        b.devices[key] = {"notify": "notify.phone", "wake_secret": "test"}
        b.sockets[key] = True
    return b


def test_action_validation():
    with pytest.raises(vol.Invalid):
        START({"target_device": "A", "actions": [BUTTON]})
    with pytest.raises(vol.Invalid):
        PROFILE({"actions": [BUTTON, BUTTON]})
    for invalid in (
        {"service": "script.turn_on"},
        {"service": "script.turn_on", "entity_id": "light.porch"},
        {"service": "script.turn_on", "entity_id": "script.all"},
        {"service": "missing_domain"},
        {**EXECUTE, "data": {"entity_id": "script.other"}},
    ):
        with pytest.raises(vol.Invalid):
            PROFILE({"actions": [{**BUTTON, "execute": invalid}]})


async def test_profile_execution(bridge):
    b = bridge
    cid = b.start({"target_device": ["A", "B"]}, "panel:1")
    assert all(
        call.kwargs["actions"] == [{"id": "chime", "label": "Ring"}]
        for call in b.send.call_args_list
    )
    press = message("call.action", cid, action_id="chime", execute={"service": "script.other"})
    for key in ("C", "panel:1"):
        with pytest.raises(ValueError):
            b.signal(key, press)
    with pytest.raises(ValueError):
        b.signal("A", message("call.action", cid, action_id="unknown"))
    b.hass.services.async_call.assert_not_called()
    b.signal("A", press)
    b.signal("B", press)
    await asyncio.sleep(0)
    b.hass.services.async_call.assert_awaited_once_with(
        "script", "turn_on", EXECUTE["data"], target={"entity_id": "script.chime"}, blocking=True
    )
    b.hass.bus.async_fire.assert_called_with(
        "callbridge_action_pressed",
        dict(call_id=cid, device_id="A", profile="intercom", action_id="chime"),
    )
    b.end(b.calls[cid])


async def test_update_replaces_binding(bridge):
    b = bridge
    cid = b.start({"target_device": "A"})
    b.update(b.calls[cid], {"actions": [{"id": "chime", "label": "Event"}]})
    b.signal("A", message("call.action", cid, action_id="chime"))
    await asyncio.sleep(0)
    b.hass.services.async_call.assert_not_called()
    b.end(b.calls[cid])


async def test_test_call_and_phone_dial_do_not_inherit_bindings(bridge):
    b = bridge
    b.notify = AsyncMock()
    b.signal("A", message("test"))
    c = next(iter(b.calls.values()))
    await asyncio.sleep(0)
    b.notify.assert_awaited_once_with(c, "A")
    b.invite(c, "A")
    assert b.send.call_args.kwargs["wake_test"] and c.fields["audio_mode"] == "alert_only"
    assert not c.fields["actions"] and not c.fields.get("camera_entity")
    b.end(c)
    b.signal("A", message("call.start", data={"target_device": "B", "profile": "intercom"}))
    c = next(iter(b.calls.values()))
    assert not c.wake_test and c.fields["audio_mode"] == "two_way" and not c.executions
    b.end(c)


async def test_execution_failure_is_redacted(bridge):
    b = bridge
    b.hass.services.async_call.side_effect = ValueError("private")
    cid = b.start({"target_device": "A"})
    b.signal("A", message("call.action", cid, action_id="chime"))
    await asyncio.sleep(0)
    b.hass.bus.async_fire.assert_called_with(
        "callbridge_action_failed",
        dict(call_id=cid, device_id="A", profile="intercom", action_id="chime"),
    )
    b.end(b.calls[cid])


async def test_script_feedback_before_hangup(bridge):
    b = bridge
    b.data["profiles"]["intercom"]["actions"][0]["hangup"] = True
    cid = b.start({"target_device": "A"})
    b.signal("A", message("call.action", cid, action_id="chime"))
    await asyncio.sleep(0)
    b.send.assert_any_call("A", "action.result", cid, action_id="chime", status="sent")
    assert cid not in b.calls


async def test_missing_script_keeps_call_open(bridge):
    b = bridge
    b.hass.states.get.return_value = None
    cid = b.start({"target_device": "A"})
    b.signal("A", message("call.action", cid, action_id="chime", hangup=True))
    await asyncio.sleep(0)
    b.send.assert_any_call("A", "action.result", cid, action_id="chime", status="failed")
    b.hass.services.async_call.assert_not_called()
    b.end(b.calls[cid])


async def test_camera_is_default_and_browser_opt_in(bridge):
    b = bridge
    cid = b.start({"target_device": "A"})
    c = b.calls[cid]
    assert c.camera_audio
    with pytest.raises(ValueError):
        b.signal("panel:1", message("call.join", cid))
    b.end(c)
    cid = b.start({"target_device": "A", "audio_peer": "panel"})
    c = b.calls[cid]
    assert not c.camera_audio
    b.signal("panel:1", message("call.join", cid))
    assert c.caller == "panel:1"
    b.end(c)
