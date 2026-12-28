import json
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
import voluptuous as vol

from custom_components.callbridge.audio_bridge import HEADER, parse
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
