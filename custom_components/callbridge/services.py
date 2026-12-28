from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.service import async_register_admin_service

from .const import DOMAIN
from .profiles import FIELDS, IDENT, START


def register(hass):
    async def handle(call):
        try:
            b = hass.data[DOMAIN]
            data = dict(call.data)
            if call.service == "start_call":
                return {"call_id": b.start(data)}
            if call.service == "send_call_update":
                b.update(b.calls[data.pop("call_id")], data)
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
        vol.Required("call_id"): IDENT,
        **{k: FIELDS[k] for k in ("title", "subtitle", "camera_entity", "actions")},
    }
    async_register_admin_service(
        hass,
        DOMAIN,
        "send_call_update",
        handle,
        schema=vol.Schema(update_fields),
    )
