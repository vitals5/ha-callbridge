import json
from copy import deepcopy
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.service import async_register_admin_service, async_set_service_schema
from homeassistant.util.yaml import load_yaml

from .call_text import automation_trigger
from .const import DOMAIN
from .profiles import FIELDS, IDENT, START


def load_templates():
    root = Path(__file__).parent
    labels = {
        language: json.loads(
            (root / "translations" / f"{language}.json").read_text(encoding="utf-8")
        )["selector"]["device"]["options"]["all"]
        for language in ("de", "en")
    }
    return load_yaml(str(root / "services.yaml")), labels


def refresh(b):
    """Populate dropdowns from the current registry without changing stored IDs."""
    templates, labels = b.service_templates
    language = b.settings["language"]
    if language == "auto":
        language = b.hass.config.language.split("-")[0]
    devices = [dict(value=k, label=d["name"]) for k, d in b.devices.items()]
    profiles = []
    for key, fields in b.data["profiles"].items():
        title = fields.get("title")
        if isinstance(title, dict):
            title = title.get(language) or title.get("en")
        profiles.append(dict(value=key, label=title or key))
    for options in (devices, profiles):
        names = [item["label"] for item in options]
        for item in options:
            if names.count(item["label"]) > 1:
                item["label"] += f" ({item['value']})"
        options.sort(key=lambda item: item["label"].casefold())
    for name, template in deepcopy(templates).items():
        fields = template["fields"]
        choices = list(devices)
        if name != "send_call_update":
            choices.insert(0, dict(value="all", label=labels.get(language, labels["en"])))
        fields["target_device"]["selector"]["select"]["options"] = choices
        if name == "start_call":
            fields["profile"]["selector"]["select"]["options"] = profiles
        async_set_service_schema(b.hass, DOMAIN, name, template)


def register(hass):
    async def handle(call):
        try:
            b = hass.data[DOMAIN]
            data = dict(call.data)
            if call.service == "start_call":
                entity, state = automation_trigger()
                if entity:
                    data.setdefault("trigger_entity", entity)
                return {"call_id": b.start(data, trigger_state=state)}
            if call.service == "send_call_update":
                if "call_id" in data:
                    target = b.calls[data.pop("call_id")]
                else:
                    device = data.pop("target_device")
                    target = next((c for c in b.calls.values() if device in c.members()), None)
                    if target is None:
                        raise ValueError
                b.update(target, data)
            else:
                for c in list(b.calls.values()):
                    if (
                        data.get("call_id") == c.id
                        or data.get("target_device") in c.members()
                        or data.get("target_device") == "all"
                    ):
                        b.end(c)
        except ValueError, KeyError, vol.Invalid:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="invalid_call"
            ) from None
        return None

    async_register_admin_service(
        hass,
        DOMAIN,
        "start_call",
        handle,
        schema=START,
        supports_response=SupportsResponse.OPTIONAL,
    )
    async_register_admin_service(
        hass,
        DOMAIN,
        "hangup_call",
        handle,
        schema=vol.Any({vol.Required("call_id"): IDENT}, {vol.Required("target_device"): IDENT}),
    )
    update_fields: dict = {
        **{k: FIELDS[k] for k in ("title", "subtitle", "camera_entity", "actions")},
    }
    async_register_admin_service(
        hass,
        DOMAIN,
        "send_call_update",
        handle,
        schema=vol.Any(
            {vol.Required("call_id"): IDENT, **update_fields},
            {vol.Required("target_device"): IDENT, **update_fields},
        ),
    )
