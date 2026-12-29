from datetime import timedelta
from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store

from . import api, services
from .const import DOMAIN
from .entity import sync
from .profiles import initial
from .runtime import Bridge

PLATFORMS = ["sensor", "binary_sensor"]


async def async_setup(hass, config):
    for view in (
        api.Devices,
        api.Control,
        api.Calls,
        api.Exchange,
        api.Snapshot,
        api.Signal,
        api.Audio,
        api.Video,
    ):
        hass.http.register_view(view())
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig("/callbridge-assets", str(Path(__file__).parent / "frontend"), False),
            StaticPathConfig("/callbridge-brand", str(Path(__file__).parent / "brand"), False),
        ]
    )
    services.register(hass)
    return True


async def async_setup_entry(hass, entry):
    store: Store[dict] = Store(hass, 1, DOMAIN, private=True)
    data = await store.async_load() or await hass.async_add_executor_job(initial)
    templates = await hass.async_add_executor_job(services.load_templates)
    b = hass.data[DOMAIN] = Bridge(hass, store, data)
    b.service_templates = templates
    services.refresh(b)

    def apply(hass, entry):
        b.settings.update(entry.options)
        services.refresh(b)
        b.changed()

    async def update(hass, entry):
        apply(hass, entry)

    entry.async_on_unload(entry.add_update_listener(update))

    async def refresh(now):
        b.changed()
        sync(b, entry.entry_id)

    entry.async_on_unload(async_track_time_interval(hass, refresh, timedelta(minutes=1)))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await panel_custom.async_register_panel(
        hass,
        DOMAIN,
        "callbridge-panel",
        sidebar_title="CallBridge",
        sidebar_icon="mdi:phone-in-talk",
        module_url="/callbridge-assets/panel.js?v=0.1.7",
        require_admin=True,
    )
    return True


async def async_unload_entry(hass, entry):
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    b = hass.data.pop(DOMAIN)
    b.closed = True
    for c in list(b.calls.values()):
        b.end(c)
    for ws in list(b.sockets.values()):
        await ws.close()
    await b.store.async_save(b.data)
    frontend.async_remove_panel(hass, DOMAIN)
    return True
