from homeassistant.core import callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity

from .const import DOMAIN


class DeviceValue(Entity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, b, key, field):
        self.b = b
        self.key = key
        self._attr_translation_key = field
        self._attr_unique_id = key + "_" + field
        self._attr_device_info = dr.DeviceInfo(
            identifiers={(DOMAIN, key)},
            name=b.devices[key]["name"],
            manufacturer="CallBridge",
            model="Android",
        )

    @property
    def available(self):
        return self.key in self.b.devices


def sync(b, entry_id):
    registry = dr.async_get(b.hass)
    for device in dr.async_entries_for_config_entry(registry, entry_id):
        if any(domain == DOMAIN and key not in b.devices for domain, key in device.identifiers):
            registry.async_remove_device(device.id)


def setup(hass, entry, add, cls, fields):
    b = hass.data[DOMAIN]
    values = {}

    @callback
    def refresh():
        new = []
        for key in b.devices:
            if key not in values:
                values[key] = [cls(b, key, f) for f in fields]
                new.extend(values[key])
        for key in list(values):
            for entity in values[key]:
                if entity.hass:
                    entity.async_write_ha_state()
            if key not in b.devices:
                values.pop(key)
        if new:
            add(new)

    entry.async_on_unload(async_dispatcher_connect(hass, DOMAIN, refresh))
    refresh()
