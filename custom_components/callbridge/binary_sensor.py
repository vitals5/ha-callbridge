from homeassistant.components.binary_sensor import BinarySensorEntity

from .entity import DeviceValue, setup


class Socket(DeviceValue, BinarySensorEntity):
    @property
    def is_on(self):
        return self.key in self.b.sockets


async def async_setup_entry(hass, entry, async_add_entities):
    setup(hass, entry, async_add_entities, Socket, ["socket"])
