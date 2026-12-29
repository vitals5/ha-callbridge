import json
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
import voluptuous as vol
from homeassistant.core import State

from custom_components.callbridge.audio_bridge import HEADER, parse
from custom_components.callbridge.call_text import automation_trigger
from custom_components.callbridge.history import diagnostics
from custom_components.callbridge.identity import Directory
from custom_components.callbridge.profiles import PROFILE, initial
from custom_components.callbridge.runtime import Bridge, message
from custom_components.callbridge.wake import command, signature


def test_pairing_rotation_and_expiry():
    d = Directory({})
    with patch("custom_components.callbridge.identity.time", return_value=0):
        old = d.issue("mobile", "test", {})
    with pytest.raises(ValueError):
        d.exchange(old, "ip")
    code = d.issue("mobile", "test", {})
    first = d.exchange(code, "ip")
    with pytest.raises(KeyError):
        d.exchange(code, "ip")
    assert d.verify(first["token"]) == first["device_id"]
    assert first["token"] not in str(d.devices)
    d.devices.clear()
    second = d.exchange(d.issue("mobile", "test", {}), "ip")
    assert not d.verify(first["token"])
    assert second["wake_secret"] != first["wake_secret"]
    for _ in range(10):
        with pytest.raises(KeyError):
            d.exchange("bad", "other")
    with pytest.raises(OverflowError):
        d.exchange("bad", "other")


def test_signature():
    nonce = "0123456789abcdef" * 2
    assert (
        signature("demo", "abc", 1000, nonce)
        == "787a6f792d14bc5b1b25661ef626d5d2522e90599ddadf1f54372643e466c91d"
    )
    m = command("private-value", "abc")
    assert "private-value" not in json.dumps(m)
    assert m["data"]["priority"] == "high" and m["data"]["ttl"] == 0
    assert {s.split(":")[0] for s in m["data"]["intent_extras"].split(",")} == {
        "sig",
        "nonce",
        "call_id",
        "ts_unix_s",
    }


@pytest.mark.parametrize("codec,n", [(1, 60), (2, 640)])
def test_packets(codec, n):
    name = "opus" if codec == 1 else "pcm16"
    packet = HEADER.pack(1, 1, codec, 7, 65535, 0xFFFFFFFF, n) + bytes(n)
    assert parse(packet, name) == 1
    for bad in [packet[:-1], bytes(12), packet + b"0", b"", b"\2" + packet[1:]]:
        with pytest.raises(ValueError):
            parse(bad, name)


@pytest.fixture
def bridge():
    b = Bridge(Mock(), Mock(), initial())
    b.changed = Mock()
    b.send = Mock()
    for key in ("A", "B", "C"):
        b.devices[key] = {"name": key, "last_seen": 0}
        b.sockets[key] = True
    return b


def test_detector_from_current_automation_only():
    def step(trigger):
        item = Mock()
        item.as_dict.return_value = {"changed_variables": {"trigger": trigger}}
        return [item]

    with patch("custom_components.callbridge.call_text.trace.trace_get") as current:
        current.return_value = None
        assert automation_trigger() == (None, None)
        current.assert_called_once_with(clear=False)
        current.return_value = {"action/0": step({"entity_id": "binary_sensor.unrelated"})}
        assert automation_trigger() == (None, None)
        for trigger in (
            {"entity_id": "binary_sensor.kitchen"},
            {"to_state": Mock(entity_id="binary_sensor.kitchen")},
            {"event": Mock(data={"entity_id": "binary_sensor.kitchen"})},
        ):
            current.return_value = {"trigger/0": step(trigger)}
            assert automation_trigger() == ("binary_sensor.kitchen", None)
        for trigger in (None, {}, {"entity_id": "bad"}, {"entity_id": ["a.b", "c.d"]}):
            current.return_value = {"trigger/1": step(trigger)}
            assert automation_trigger() == (None, None)


async def test_detector_in_call_and_speech(bridge):
    b = bridge
    states = {"binary_sensor.kitchen": Mock(), "binary_sensor.hall": Mock()}
    states["binary_sensor.kitchen"].name = "Kitchen"
    states["binary_sensor.hall"].name = "Hall"
    b.hass.states.get.side_effect = states.get
    profile = b.data["profiles"]["alarm"] = PROFILE(
        dict(
            title={"en": "Alarm at {entity_name}", "de": "Alarm · {entity_name}"},
            subtitle="{entity_name} detected smoke",
            tts_message="Check {entity_name}. Repeat, {entity_name}.",
            fallback_entity="binary_sensor.hall",
            actions=[dict(id="ack", label="{entity_name}")],
        )
    )
    first = b.calls[
        b.start(dict(target_device="A", profile="alarm", trigger_entity="binary_sensor.kitchen"))
    ]
    invite = b.send.call_args.kwargs
    assert invite["title"] == {"en": "Alarm at Kitchen", "de": "Alarm · Kitchen"}
    assert invite["subtitle"] == "Kitchen detected smoke"
    assert invite["tts_message"] == "Check Kitchen. Repeat, Kitchen."
    assert invite["actions"][0]["label"] == "{entity_name}"
    assert "fallback_entity" not in invite and "trigger_entity" not in invite
    second = b.calls[b.start(dict(target_device="B", profile="alarm"))]
    assert second.fields["subtitle"] == "Hall detected smoke"
    states.clear()
    b.update(first, {"subtitle": "Still active at {entity_name}"})
    assert b.send.call_args.kwargs["subtitle"] == "Still active at Kitchen"
    assert profile["title"]["en"] == "Alarm at {entity_name}"
    assert profile["fallback_entity"] == "binary_sensor.hall"
    b.end(first)
    b.end(second)
    manual = b.calls[b.start(dict(target_device="A", profile="alarm"))]
    assert manual.fields["subtitle"] == "CallBridge detected smoke"
    b.end(manual)


async def test_value_snapshot_and_subtitle(bridge):
    b = bridge
    entity = "input_text.alarm"
    snapshot = State(entity, "Kitchen", {"friendly_name": "Last detector"})
    b.hass.states.get.return_value = State(entity, "Reset")
    step = Mock()
    step.as_dict.return_value = {"changed_variables": {"trigger": {"to_state": snapshot}}}
    with patch(
        "custom_components.callbridge.call_text.trace.trace_get", return_value={"trigger/0": [step]}
    ):
        source, state = automation_trigger()
    assert source == entity and state is snapshot
    profile = b.data["profiles"]["alarm"] = PROFILE(
        dict(
            title="Alarm · {entity_value}",
            subtitle={"de": "  ", "en": "Existing subtitle"},
            tts_message="Check {entity_value}.",
        )
    )
    call = b.calls[
        b.start(
            dict(target_device="A", profile="alarm", trigger_entity=source), trigger_state=state
        )
    ]
    invite = b.send.call_args.kwargs
    assert invite["title"] == "Alarm · Kitchen"
    assert invite["tts_message"] == "Check Kitchen."
    assert invite["subtitle"] == {"de": "Check Kitchen.", "en": "Existing subtitle"}
    assert profile["subtitle"]["de"] == "  "
    b.update(call, {"subtitle": "Location · {entity_value}"})
    assert b.send.call_args.kwargs["subtitle"] == "Location · Kitchen"
    b.update(call, {"subtitle": ""})
    assert b.send.call_args.kwargs["subtitle"] == "Check Kitchen."
    b.end(call)


async def test_entity_value_sources_and_literal_expansion(bridge):
    b = bridge
    states = {
        "sensor.reading": State("sensor.reading", "0", {"friendly_name": "Reading"}),
        "input_text.detail": State("input_text.detail", "{entity_name} $&"),
    }
    b.hass.states.get.side_effect = states.get
    profile = b.data["profiles"]["measurement"] = PROFILE(
        dict(
            title="{entity_name} · {entity_value}",
            fallback_entity="input_text.detail",
            tts_message="{entity_value}",
        )
    )
    data = dict(target_device="A", profile="measurement", trigger_entity="sensor.reading")
    c = b.calls[b.start(data, trigger_state=State("binary_sensor.door", "on"))]
    assert c.fields["title"] == "Reading · 0"
    assert c.subtitle == "0"
    b.end(c)
    profile["fixed_entity"] = True
    c = b.calls[b.start(data)]
    assert b.send.call_args.kwargs["subtitle"] == "{entity_name} $&"
    assert "fixed_entity" not in b.send.call_args.kwargs
    b.end(c)
    c = b.calls[b.start(dict(target_device="A", title="{entity_value}"))]
    assert c.fields["title"] == "unknown" and c.subtitle == ""
    b.end(c)


async def test_phone_to_phone(bridge):
    b = bridge
    cid = b.start({"target_device": "all", "profile": "door"}, "C")
    c = b.calls[cid]
    assert c.targets == {"A", "B"}
    b.signal("A", message("call.ringing", cid))
    accept = message("call.accept", cid, codec="opus", sample_rate=16000, frame_ms=20)
    b.signal("A", accept)
    assert c.members() == {"A", "C"} and "B" not in c.tokens
    b.send.assert_any_call("B", "call.answered_elsewhere", cid, reason="answered_elsewhere")
    with pytest.raises(ValueError):
        b.signal("B", accept)
    with pytest.raises(ValueError):
        b.signal("B", message("call.action", cid, action_id="unlock"))
    with pytest.raises(ValueError):
        b.signal("A", message("call.action", cid, action_id="other"))
    b.signal("A", message("call.action", cid, action_id="unlock"))
    assert not b.calls and c.timer.cancelled()
    b.hass.bus.async_fire.assert_any_call(
        "callbridge_action_pressed",
        dict(call_id=cid, device_id="A", profile="door", action_id="unlock"),
    )
    export = json.dumps(diagnostics(b.data))
    assert "unlock" not in export and "device_id" not in export and cid not in export


async def test_limits(bridge):
    b = bridge
    cid = b.start(dict(target_device="A", audio_mode="alert_only"))
    with pytest.raises(ValueError):
        b.start(dict(target_device="A"))
    with pytest.raises(ValueError):
        b.signal("A", message("call.accept", cid))
    b.end(b.calls[cid], "missed")
    assert b.data["history"][0]["result"] == "missed"
    with pytest.raises(vol.Invalid):
        PROFILE({"actions": [{"id": "a", "label": "A"}] * 4})


def test_translations():
    def keys(d):
        return {k: keys(v) for k, v in d.items()} if isinstance(d, dict) else None

    for folder in ("custom_components/callbridge/translations", "frontend/src/i18n"):
        en, de = (
            keys(json.loads((Path(folder) / f"{lang}.json").read_text())) for lang in ("en", "de")
        )
        assert en == de
    en, de = (
        {
            e.attrib["name"]
            for e in ET.parse(f"android/app/src/main/res/values{s}/strings.xml").getroot()
        }
        for s in ("", "-de")
    )
    assert en == de


def test_blueprints():
    from homeassistant.components.blueprint.schemas import BLUEPRINT_SCHEMA
    from homeassistant.util.yaml import load_yaml

    for lang in ("en", "de"):
        doc = load_yaml(f"blueprints/automation/callbridge/door_{lang}.yaml")
        assert BLUEPRINT_SCHEMA(doc)["blueprint"]["domain"] == "automation"


def test_camera_limits():
    main = "camera.front"
    extra = [f"camera.side_{i}" for i in range(4)]
    assert PROFILE(dict(camera_entity=main, extra_cameras=extra))["extra_cameras"] == extra
    for invalid in [extra + ["camera.fifth"], [main], ["light.kitchen"], extra[:1] * 2]:
        with pytest.raises(vol.Invalid):
            PROFILE(dict(camera_entity=main, extra_cameras=invalid))
    with pytest.raises(vol.Invalid):
        PROFILE(dict(extra_cameras=extra))


async def test_history_is_device_scoped(bridge):
    b = bridge
    for i in range(12):
        cid = b.start(dict(target_device="A", title=str(i), tts_message="private"))
        b.end(b.calls[cid], "missed")
    assert b.recent("B") == []
    assert [r["title"] for r in b.recent("A")] == [str(i) for i in range(11, 1, -1)]
    assert "private" not in str(b.recent("A"))
    cid = b.start(dict(target_device="B"), "C")
    b.end(b.calls[cid], "declined")
    assert b.recent("C")[0]["outgoing"] and not b.recent("B")[0]["outgoing"]
    b.settings["retention_days"] = 0
    assert b.recent("A") == []


def test_service_choices(bridge):
    from custom_components.callbridge import services

    b = bridge
    b.service_templates = services.load_templates()
    b.settings["language"] = "de"
    b.devices["A"]["name"] = "Kitchen"
    with patch.object(services, "async_set_service_schema") as setter:
        services.refresh(b)
        fields = {call.args[2]: call.args[3]["fields"] for call in setter.call_args_list}
    assert set(fields["start_call"]) == {"target_device", "profile"}
    assert set(fields["hangup_call"]) == {"target_device"}
    assert {"value": "A", "label": "Kitchen"} in fields["start_call"]["target_device"]["selector"][
        "select"
    ]["options"]
    assert {"value": "door", "label": "Haustür"} in fields["start_call"]["profile"]["selector"][
        "select"
    ]["options"]
    assert "all" not in {
        opt["value"]
        for opt in fields["send_call_update"]["target_device"]["selector"]["select"]["options"]
    }
