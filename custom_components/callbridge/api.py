"""Home Assistant HTTP views with separate device and administrator trust domains."""

import asyncio
import hmac
from secrets import token_urlsafe
from time import time
from urllib.parse import urlencode

import voluptuous as vol
from aiohttp import WSMsgType, web
from homeassistant.components.http import KEY_HASS, KEY_HASS_USER, HomeAssistantView

from . import services
from .audio_bridge import parse
from .camera_peer import CameraSession
from .const import BASE, DOMAIN
from .history import diagnostics, prune
from .profiles import IDENT, PROFILE, SETTINGS, TEXT, origin

INVALID = (KeyError, ValueError, TypeError, vol.Invalid, AttributeError)
PRIVATE = {"Cache-Control": "no-store"}


def bridge(request):
    if not (b := request.app[KEY_HASS].data.get(DOMAIN)):
        raise web.HTTPServiceUnavailable
    return b


def admin(request):
    if not request[KEY_HASS_USER].is_admin:
        raise web.HTTPForbidden
    return bridge(request)


def bearer(request):
    auth = request.headers.get("Authorization", "")
    return auth[7:] if auth.startswith("Bearer ") else ""


def notifiers(b):
    from homeassistant.util import slugify

    excluded = {
        "mobile_app_" + slugify(e.data["device_name"])
        for e in b.hass.config_entries.async_entries("mobile_app")
        if e.data.get("device_name") and e.data.get("os_name", "android").lower() != "android"
    }
    return [
        "notify." + s
        for s in b.hass.services.async_services().get("notify", {})
        if s.startswith("mobile_app_") and s not in excluded
    ]


def directory(b):
    return [
        dict(
            device_id=k,
            status=b.status(k),
            online=k in b.sockets,
            **{f: v for f, v in d.items() if f not in ("hash", "wake_secret")},
        )
        for k, d in b.devices.items()
    ]


def participant(c, token):
    if c and token and token.isascii():
        for key, value in c.tokens.items():
            if hmac.compare_digest(token, value):
                return key
    return None


class Devices(HomeAssistantView):
    url = BASE + "/devices"
    name = "api:callbridge:devices"

    async def get(self, request):
        return self.json(directory(admin(request)), headers=PRIVATE)

    async def delete(self, request):
        b = admin(request)
        try:
            b.revoke(request.query["device_id"])
            services.refresh(b)
        except KeyError:
            raise web.HTTPNotFound from None
        await b.store.async_save(b.data)
        return self.json({})


class Control(HomeAssistantView):
    url = BASE + "/control"
    name = "api:callbridge:control"

    async def post(self, request):
        b = admin(request)
        try:
            m = await request.json()
            op = m["op"]
            if op == "state":
                prune(b.data)
                return self.json(
                    dict(
                        **{k: b.data[k] for k in ("profiles", "settings", "history")},
                        devices=directory(b),
                        notify=notifiers(b),
                        calls=[
                            dict(
                                call_id=c.id,
                                profile=c.profile,
                                title=c.fields["title"],
                                subtitle=c.fields["subtitle"],
                                active=bool(c.winner),
                                available=not c.caller
                                and not c.camera_audio
                                and c.fields["audio_mode"] == "two_way",
                            )
                            for c in b.calls.values()
                        ],
                    ),
                    headers=PRIVATE,
                )
            if op == "ticket":
                return self.json({"ticket": b.directory.ticket()}, headers=PRIVATE)
            if op == "diagnostics":
                return self.json(diagnostics(b.data))
            if op == "pair":
                if m["notify"] not in notifiers(b):
                    raise ValueError
                config = b.hass.config

                def secure(url):
                    return origin(url) if url and url.startswith("https://") else ""

                urls = dict(
                    internal_url=secure(config.internal_url),
                    external_url=secure(config.external_url),
                )
                host = urls["external_url"] or urls["internal_url"] or origin(m["origin"])
                if not host:
                    raise ValueError
                if not any(urls.values()):
                    urls["external_url"] = host
                code = b.directory.issue(m["notify"], TEXT(m["name"]) or m["notify"], urls)
                return self.json(
                    {"link": "callbridge://pair?" + urlencode(dict(url=host, code=code))},
                    headers=PRIVATE,
                )
            if op == "settings":
                b.data["settings"].update(SETTINGS(m["fields"]))
            elif op == "profile":
                profile_id = IDENT(m["id"])
                if m.get("create") and profile_id in b.data["profiles"]:
                    raise ValueError
                fields = PROFILE(m["fields"])
                for action in fields.get("actions", []):
                    if (execution := action.get("execute")) and not b.hass.services.has_service(
                        *execution["service"].split(".")
                    ):
                        raise ValueError
                b.data["profiles"][profile_id] = fields
            elif op == "test":
                b.test_wake(m["device_id"])
            elif op == "delete" and m["id"] != "intercom":
                del b.data["profiles"][m["id"]]
            elif op == "end":
                b.end(b.calls[m["call_id"]])
            else:
                raise ValueError
            if op in ("profile", "delete", "settings"):
                services.refresh(b)
            b.changed()
            return self.json({})
        except INVALID:
            raise web.HTTPBadRequest from None


class Calls(HomeAssistantView):
    url = BASE + "/calls"
    name = "api:callbridge:calls"

    async def post(self, request):
        try:
            return self.json({"call_id": admin(request).start(await request.json())})
        except INVALID:
            raise web.HTTPBadRequest from None


class Exchange(HomeAssistantView):
    url = BASE + "/pair/exchange"
    name = "api:callbridge:exchange"
    requires_auth = False
    max_body_size = 2048

    async def post(self, request):
        b = bridge(request)
        try:
            result = b.directory.exchange((await request.json())["code"], request.remote)
            services.refresh(b)
            b.changed()
            await b.store.async_save(b.data)
            return self.json(result, headers=PRIVATE)
        except OverflowError:
            raise web.HTTPTooManyRequests from None
        except INVALID:
            raise web.HTTPForbidden from None


class Snapshot(HomeAssistantView):
    url = BASE + "/snapshot/{call_id}"
    name = "api:callbridge:snapshot"
    requires_auth = False

    async def get(self, request, call_id):
        b = bridge(request)
        c = b.calls.get(call_id)
        token = bearer(request)
        if not participant(c, token):
            raise web.HTTPForbidden
        if not (camera := c.fields.get("camera_entity")):
            raise web.HTTPNotFound
        mime, image = await b.camera.snapshot(camera)
        if mime not in ("image/jpeg", "image/png", "image/webp") or not participant(
            b.calls.get(call_id), token
        ):
            raise web.HTTPForbidden
        return web.Response(body=image, content_type=mime, headers=PRIVATE)


async def credential(ws, request):
    if token := bearer(request):
        return token
    try:
        data = await ws.receive_json(timeout=4)
        if isinstance(data["token"], str):
            return data["token"]
    except (*INVALID, TimeoutError):
        pass
    return ""


class Signal(HomeAssistantView):
    url = BASE + "/ws/signal"
    name = "api:callbridge:signal"
    requires_auth = False

    async def get(self, request):
        b = bridge(request)
        ws = web.WebSocketResponse(heartbeat=22, max_msg_size=16384)
        await ws.prepare(request)
        token = await credential(ws, request)
        key = b.directory.verify(token)
        if not key and b.directory.tickets.pop(token, 0) > time():
            key = "panel:" + token_urlsafe(12)
        if not key or b.closed:
            await ws.close(code=4003)
            return ws
        if key in b.devices:
            b.devices[key]["last_seen"] = int(time())
        if old := b.sockets.get(key):
            b.hass.async_create_task(old.close())
        b.sockets[key] = ws
        b.changed()
        try:
            b.send(
                key,
                "ready",
                recent=b.recent(key) if key in b.devices else [],
                calls=[c.id for c in b.calls.values() if key in c.members()],
                devices=[dict(id=k, name=d["name"]) for k, d in b.devices.items() if k != key],
            )
            for c in b.calls.values():
                if key in c.members():
                    b.invite(c, key)
            async for msg in ws:
                if msg.type != WSMsgType.TEXT or b.sockets.get(key) != ws:
                    break
                try:
                    if key in b.devices:
                        b.devices[key]["last_seen"] = int(time())
                    b.signal(key, msg.json())
                except (*INVALID, OverflowError):
                    b.send(key, "error")
        finally:
            if b.sockets.get(key) == ws:
                del b.sockets[key]
                if key in b.devices:
                    b.devices[key]["last_seen"] = int(time())
                if not b.closed:
                    b.changed()
                    asyncio.get_running_loop().call_later(8, b.disconnect, key)
        return ws


class Video(HomeAssistantView):
    """Serve only the newest camera image to authorized participants."""

    url = BASE + "/ws/video/{call_id}"
    name = "api:callbridge:video"
    requires_auth = False

    async def get(self, request, call_id):
        b = bridge(request)
        ws = web.WebSocketResponse(heartbeat=22, max_msg_size=1500, compress=False)
        await ws.prepare(request)
        token = await credential(ws, request)
        c = b.calls.get(call_id)
        slot = request.query.get("slot", "0")
        if (
            not participant(c, token)
            or slot not in ("0", "1", "2", "3", "4")
            or int(slot) >= len(c.cameras)
        ):
            await ws.close(code=4003)
            return ws
        index = int(slot)
        cameras = c.cameras
        camera = cameras[index]

        async def frames():
            last = None
            while (
                not ws.closed and participant(b.calls.get(call_id), token) and c.cameras == cameras
            ):
                session = c.camera_session
                if index:
                    session = c.secondary.get(index)
                    if c.winner and session is None:
                        session = c.secondary[index] = CameraSession(
                            b.hass, camera, None, None, lambda _: None, video_only=True
                        )
                        session.start()
                live = session and session.latest
                if live:
                    if live is last:
                        await asyncio.sleep(0.05)
                        continue
                    image = live
                    last = live
                else:
                    try:
                        _, image = await b.camera.snapshot(camera)
                    except Exception:
                        await asyncio.sleep(1)
                        continue
                if not participant(b.calls.get(call_id), token) or c.cameras != cameras:
                    return
                if 0 < len(image) <= 3000000:
                    async with asyncio.timeout(2):
                        await ws.send_bytes(image)
                await asyncio.sleep(0.08 if live else 1)

        task = asyncio.create_task(frames())
        reader = asyncio.create_task(ws.receive())
        try:
            await asyncio.wait((reader, task), return_when=asyncio.FIRST_COMPLETED)
        finally:
            reader.cancel()
            task.cancel()
            await asyncio.gather(reader, task, return_exceptions=True)
            await ws.close()
        return ws


class Audio(HomeAssistantView):
    url = BASE + "/ws/audio/{call_id}"
    name = "api:callbridge:audio"
    requires_auth = False

    async def get(self, request, call_id):
        b = bridge(request)
        ws = web.WebSocketResponse(heartbeat=22, max_msg_size=1500, compress=False)
        await ws.prepare(request)
        token = await credential(ws, request)
        c = b.calls.get(call_id)
        key = participant(c, token)
        if not key or not c.winner or key in c.media or (c.camera_audio and key != c.winner):
            await ws.close(code=4003)
            return ws
        c.media[key] = ws
        try:
            if c.camera_audio:

                def status_changed(status):
                    c.camera_status = status
                    b.send(key, "camera.status", c.id, status=status)

                c.camera_session = CameraSession(
                    b.hass,
                    c.fields["camera_entity"],
                    c.codec,
                    ws.send_bytes,
                    status_changed,
                )
                c.camera_session.start()
            async for msg in ws:
                if msg.type != WSMsgType.BINARY or call_id not in b.calls:
                    break
                packet = msg.data
                kind = parse(packet, c.codec)
                if kind == 3:
                    await ws.send_bytes(packet[:1] + b"\x04" + packet[2:])
                if kind == 1 and c.camera_session:
                    c.camera_session.send(packet)
                elif kind == 1:
                    for peer, other in list(c.media.items()):
                        if peer != key:
                            async with asyncio.timeout(0.15):
                                await other.send_bytes(packet)
        except ValueError, TimeoutError, ConnectionError, RuntimeError:
            pass
        finally:
            c.media.pop(key, None)
            b.end(c, "error")
            await ws.close()
        return ws
