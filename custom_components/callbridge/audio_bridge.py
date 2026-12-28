from struct import Struct
from typing import Protocol

HEADER = Struct(">BBBBHIH")


class AudioEndpointAdapter(Protocol):
    async def snapshot(self, entity_id: str) -> tuple[str, bytes]: ...
    async def send(self, packet: bytes) -> None: ...
    async def receive(self) -> bytes: ...
    async def close(self) -> None: ...


class CameraSnapshot:
    def __init__(self, hass):
        self.hass = hass

    async def snapshot(self, entity_id):
        from homeassistant.components.camera import async_get_image

        image = await async_get_image(self.hass, entity_id, timeout=5, width=800)
        return image.content_type, image.content


def parse(packet: bytes, codec: str) -> int:
    if len(packet) < 12:
        raise ValueError
    v, kind, c, flags, _, _, n = HEADER.unpack_from(packet)
    if (
        v != 1
        or kind not in (1, 2, 3, 4)
        or flags > 7
        or c != (1 if codec == "opus" else 2)
        or n != len(packet) - 12
    ):
        raise ValueError
    if kind == 1:
        if not (1 <= n <= 1275 if c == 1 else n == 640):
            raise ValueError
    elif n:
        raise ValueError
    return kind
