from homeassistant.components.sensor import SensorDeviceClass, SensorEntity

from .entity import DeviceValue, setup


class Metric(DeviceValue, SensorEntity):
    def __init__(self, b, key, field):
        super().__init__(b, key, field)
        if field == "wake_ms":
            self._attr_native_unit_of_measurement = "ms"
        else:
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = (
                ["idle", "ringing", "active", "offline"]
                if field == "status"
                else [
                    "answered",
                    "declined",
                    "missed",
                    "error",
                    "busy",
                    "answered_elsewhere",
                    "action",
                    "remote_hangup",
                ]
            )

    @property
    def native_value(self):
        if self.translation_key == "status":
            return self.b.status(self.key)
        return self.b.devices.get(self.key, {}).get(self.translation_key)


async def async_setup_entry(hass, entry, async_add_entities):
    setup(hass, entry, async_add_entities, Metric, ["status", "wake_ms", "result"])
