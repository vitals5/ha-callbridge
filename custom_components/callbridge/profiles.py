import json
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.helpers import config_validation as cv

from .const import DEFAULTS

IDENT = vol.All(str, vol.Match(r"^[A-Za-z0-9_-]{1,64}$"))
TEXT = vol.All(str, vol.Length(max=256))
MODE = vol.In(["two_way", "one_way_in", "alert_only"])
LABEL = vol.Any(TEXT, {vol.Required("en"): TEXT, vol.Required("de"): TEXT})
ACTION = {
    vol.Required("id"): IDENT,
    vol.Required("label"): LABEL,
    "icon": TEXT,
    "hangup": bool,
}
FIELDS = {
    "title": LABEL,
    "subtitle": LABEL,
    "icon": TEXT,
    "color": vol.Match(r"^#[0-9a-fA-F]{6}$"),
    "timeout_s": vol.All(int, vol.Range(min=10, max=120)),
    "audio_mode": MODE,
    "audio_peer": vol.In(["camera", "panel"]),
    "output": vol.In(["auto", "speaker", "earpiece", "headset"]),
    "extra_cameras": vol.All([vol.Match(r"^camera\.[a-z0-9_]+$")], vol.Length(max=4), vol.Unique()),
    "camera_entity": vol.Match(r"^(camera\.[a-z0-9_]+)?$"),
    "ringtone": TEXT,
    "vibration": vol.All([vol.All(int, vol.Range(min=0, max=5000))], vol.Length(max=16)),
    "dnd": bool,
    "tts_message": TEXT,
    "announce": bool,
    "actions": vol.All([ACTION], vol.Length(max=3)),
}
TARGETED = {
    "script.turn_on",
    "scene.turn_on",
    "button.press",
    "input_button.press",
    "automation.trigger",
    "switch.toggle",
    "light.toggle",
    "switch.turn_on",
    "switch.turn_off",
    "light.turn_on",
    "light.turn_off",
}


def validate_execution(value):
    service = value["service"]
    entity = value.get("entity_id", "")
    if service in TARGETED and (
        not entity.startswith(service.split(".")[0] + ".") or entity.endswith(".all")
    ):
        raise vol.Invalid("invalid_target")
    if "entity_id" in value.get("data", {}):
        raise vol.Invalid("duplicate_target")
    return value


EXECUTION = vol.All(
    {
        vol.Required("service"): vol.All(str, vol.Match(r"^[a-z0-9_]+\.[a-z0-9_]+$")),
        "entity_id": vol.All(str, vol.Match(r"^[a-z0-9_]+\.[a-z0-9_]+$")),
        "data": dict,
    },
    validate_execution,
)


def unique_buttons(actions):
    if len({a["id"] for a in actions}) != len(actions):
        raise vol.Invalid("duplicate_button")
    return actions


def validate_cameras(fields):
    extra = fields.get("extra_cameras", [])
    if extra and (not fields.get("camera_entity") or fields["camera_entity"] in extra):
        raise vol.Invalid("invalid_cameras")
    return fields


PROFILE = vol.All(
    vol.Schema(
        {
            **FIELDS,
            "fallback_entity": cv.entity_id,
            "fixed_entity": bool,
            "actions": vol.All(
                [{**ACTION, "execute": EXECUTION}], vol.Length(max=3), unique_buttons
            ),
        }
    ),
    validate_cameras,
)
START_FIELDS: dict = {
    **FIELDS,
    vol.Required("target_device"): vol.Any(IDENT, vol.All([IDENT], vol.Length(min=1))),
    "profile": IDENT,
    "trigger_entity": cv.entity_id,
    "wake_tier_override": vol.In([1, 2]),
}
START = vol.Schema(START_FIELDS)
BASE_PROFILE = dict(
    title="CallBridge",
    subtitle="",
    icon="mdi:phone",
    color="#13766c",
    timeout_s=30,
    audio_mode="two_way",
    actions=[],
)


def origin(value):
    if not value:
        return ""
    parsed = urlsplit(value)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.path.strip("/")
        or parsed.query
        or parsed.fragment
        or "\\" in value
    ):
        raise vol.Invalid("invalid_origin")
    return value.rstrip("/")


SETTINGS = vol.Schema(
    {
        "language": vol.In(["auto", "en", "de"]),
        "codec": vol.In(["opus", "pcm16"]),
        "jitter_ms": vol.All(int, vol.Range(min=60, max=120)),
        "retention_days": vol.All(int, vol.Range(min=0, max=365)),
        "relay_base_url": origin,
        "max_duration_s": vol.All(int, vol.Range(min=10, max=7200)),
        "max_calls": vol.All(int, vol.Range(min=1, max=10)),
    }
)


def initial():
    return dict(
        settings=DEFAULTS.copy(),
        devices={},
        history=[],
        profiles={
            "intercom": BASE_PROFILE.copy(),
            "door": json.loads(
                Path(__file__).with_name("defaults.json").read_text(encoding="utf-8")
            ),
        },
    )
