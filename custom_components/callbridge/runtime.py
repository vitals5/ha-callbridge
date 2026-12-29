"""Call transitions run without awaits. Only network I/O runs in tasks."""

import asyncio
from dataclasses import dataclass, field
from secrets import token_urlsafe
from time import time

from homeassistant.helpers.dispatcher import async_dispatcher_send

from .audio_bridge import CameraSnapshot
from .call_text import Detector, detector_text, display_subtitle, render_call_text
from .const import BASE, DOMAIN
from .history import prune
from .identity import Directory
from .profiles import BASE_PROFILE, FIELDS, START, validate_cameras
from .wake import command


def message(kind, cid="", **values):
    return dict(v=1, type=kind, call_id=cid, ts_ms=int(time() * 1000), **values)


@dataclass
class Call:
    id: str
    profile: str
    fields: dict
    caller: str
    targets: set[str]
    tiers: dict
    detector: Detector
    wake_test: bool = False
    executions: dict = field(default_factory=dict)
    pressed: set[str] = field(default_factory=set)
    created: float = field(default_factory=time)
    winner: str = ""
    tokens: dict = field(default_factory=dict)
    media: dict = field(default_factory=dict)
    wake: dict = field(default_factory=dict)
    rtts: list = field(default_factory=list)
    action: str = ""
    codec: str = ""
    timer: asyncio.TimerHandle | None = None

    camera_session: object | None = None
    secondary: dict = field(default_factory=dict)
    camera_status: str = ""

    @property
    def subtitle(self):
        return display_subtitle(self.fields)

    @property
    def cameras(self):
        if main := self.fields.get("camera_entity"):
            return [main, *self.fields.get("extra_cameras", [])]
        return []

    @property
    def camera_audio(self):
        return bool(
            self.fields.get("camera_entity")
            and self.fields["audio_mode"] == "two_way"
            and self.fields.get("audio_peer", "camera") == "camera"
        )

    def members(self):
        return self.targets | ({self.caller} if self.caller else set())


class Bridge:
    service_templates: tuple

    def __init__(self, hass, store, data):
        self.hass = hass
        self.store = store
        self.data = data
        self.devices = data["devices"]
        self.directory = Directory(self.devices)
        self.calls: dict[str, Call] = {}
        self.sockets: dict = {}
        self.camera = CameraSnapshot(hass)
        self.closed = False

    @property
    def settings(self):
        return self.data["settings"]

    def changed(self):
        prune(self.data)
        self.store.async_delay_save(lambda: self.data, 1)
        async_dispatcher_send(self.hass, DOMAIN)

    def send(self, key, kind, cid="", **values):
        if ws := self.sockets.get(key):
            self.hass.async_create_task(self.write(ws, message(kind, cid, **values)))

    async def write(self, ws, msg):
        try:
            await ws.send_json(msg)
        except ConnectionError, RuntimeError:
            pass

    def emit(self, c, name, key="", **extra):
        self.hass.bus.async_fire(
            "callbridge_" + name,
            dict(call_id=c.id, profile=c.profile, device_id=key, **extra),
        )
        self.changed()

    def status(self, key):
        for c in self.calls.values():
            if key in c.members():
                return "active" if c.winner else "ringing"
        return (
            "idle"
            if key in self.sockets or time() - self.devices[key]["last_seen"] < 90
            else "offline"
        )

    def test_wake(self, key):
        if key not in self.devices:
            raise ValueError
        return self.start(
            dict(target_device=key, wake_tier_override=1, audio_mode="alert_only"), wake_test=True
        )

    def start(self, data, caller="", *, wake_test=False, plain=False, trigger_state=None):
        data = START(data)
        target = data["target_device"]
        targets = set(
            self.devices if target == "all" else [target] if isinstance(target, str) else target
        )
        targets.discard(caller)
        if (
            not targets
            or not targets <= self.devices.keys()
            or len(self.calls) >= self.settings["max_calls"]
        ):
            raise ValueError
        for other in self.calls.values():
            if caller and caller in other.members():
                raise ValueError
            targets -= other.members()
        if not targets:
            raise ValueError
        profile = data.get("profile", "intercom")
        fields = {
            **BASE_PROFILE,
            **({} if wake_test or plain else self.data["profiles"][profile]),
            **{k: v for k, v in data.items() if k in FIELDS},
        }
        validate_cameras(fields)
        detector = detector_text(
            self.hass,
            data.get("trigger_entity"),
            fields.pop("fallback_entity", None),
            fields.pop("fixed_entity", False),
            trigger_state,
        )
        render_call_text(fields, detector)
        tiers = {k: data.get("wake_tier_override", 2 if k in self.sockets else 1) for k in targets}
        c = Call(
            token_urlsafe(16),
            profile,
            fields,
            caller,
            targets,
            tiers,
            wake_test=wake_test,
            detector=detector,
        )
        # Keep server-side action configuration out of every signaling message.
        c.executions = {a["id"]: a["execute"] for a in fields["actions"] if "execute" in a}
        fields["actions"] = [
            {k: a[k] for k in ("id", "label", "icon", "hangup") if k in a}
            for a in fields["actions"]
        ]
        self.calls[c.id] = c
        c.timer = asyncio.get_running_loop().call_later(fields["timeout_s"], self.end, c, "missed")
        self.emit(c, "call_started", caller, targets=list(targets))
        if caller:
            self.invite(c, caller)
        for key in list(targets):
            if tiers[key] == 1:
                self.hass.async_create_task(self.notify(c, key))
            elif key in self.sockets:
                self.invite(c, key)
            else:
                self.reject(c, key, "error")
        return c.id

    async def notify(self, c, key):
        if key not in self.devices or c.id not in self.calls:
            return
        d = self.devices[key]
        try:
            await self.hass.services.async_call(
                "notify",
                d["notify"].split(".")[1],
                command(d["wake_secret"], c.id),
                blocking=True,
            )
        except Exception:
            if key in c.targets and not c.winner and c.id in self.calls:
                self.reject(c, key, "error")

    def invite(self, c, key, update=False):
        s = self.settings
        token = c.tokens.setdefault(key, token_urlsafe(32))
        self.send(
            key,
            "call.update" if update else "call.active" if c.winner else "call.invite",
            c.id,
            profile=c.profile,
            **{**c.fields, "subtitle": c.subtitle},
            wake_test=c.wake_test,
            camera_audio=c.camera_audio,
            camera_status=c.camera_status,
            video_urls=[f"{BASE}/ws/video/{c.id}?slot={i}" for i in range(len(c.cameras))],
            video_url=f"{BASE}/ws/video/{c.id}" if c.fields.get("camera_entity") else "",
            audio_token=token,
            codec=c.codec or s["codec"],
            codecs=[s["codec"]] + (["pcm16"] if s["codec"] == "opus" else []),
            jitter_ms=s["jitter_ms"],
            relay_base_url=s["relay_base_url"],
            outgoing=c.caller == key,
            snapshot_url=f"{BASE}/snapshot/{c.id}" if c.fields.get("camera_entity") else "",
        )

    def recent(self, key):
        prune(self.data)
        return [
            {k: row[k] for k in ("time", "title", "profile", "result", "outgoing") if k in row}
            for row in reversed(self.data["history"])
            if row["device_id"] == key and not row.get("wake_test")
        ][:10]

    def record(self, c, key, result):
        row = dict(
            time=time(),
            profile=c.profile,
            device_id=key,
            title=c.fields["title"],
            outgoing=key == c.caller,
            wake_test=c.wake_test,
            tier=c.tiers.get(key),
            wake_ms=c.wake.get(key),
            result=result,
            action=c.action,
            codec=c.codec,
            rtt_ms=round(sum(c.rtts) / len(c.rtts)) if c.rtts else None,
        )
        self.data["history"].append(row)
        if key in self.devices:
            self.devices[key]["result"] = result

    def end(self, c, reason="remote_hangup"):
        if not self.calls.pop(c.id, None):
            return
        if c.timer:
            c.timer.cancel()
        for key in c.members():
            self.send(key, "call.hangup", c.id, reason=reason)
            if key in self.devices:
                self.record(
                    c,
                    key,
                    "error" if reason == "error" else "answered" if c.winner else reason,
                )
                if reason == "missed" and key in c.targets:
                    self.emit(c, "call_missed", key)
        if c.camera_session:
            c.camera_session.stop()
        for session in c.secondary.values():
            session.stop()
        c.secondary.clear()
        for ws in c.media.values():
            self.hass.async_create_task(ws.close())
        self.emit(c, "call_ended", c.winner, reason=reason)

    def reject(self, c, key, reason):
        c.targets.remove(key)
        c.tokens.pop(key, None)
        self.record(c, key, reason)
        self.send(key, "call.hangup", c.id, reason=reason)
        if reason == "declined":
            self.emit(c, "call_declined", key)
        if not c.targets:
            self.end(c, reason)
        self.changed()

    def update(self, c, fields):
        if c.winner and fields.get("camera_entity", c.fields.get("camera_entity")) != c.fields.get(
            "camera_entity"
        ):
            raise ValueError
        if fields.get("camera_entity") == "":
            fields["extra_cameras"] = []
        validate_cameras({**c.fields, **fields})
        if "actions" in fields:
            c.executions.clear()
        render_call_text(fields, c.detector)
        c.fields.update(fields)
        for key in c.members():
            self.invite(c, key, update=True)

    def action_result(self, c: Call, key, action_id, status):
        if self.calls.get(c.id) is c and key in c.targets:
            self.send(key, "action.result", c.id, action_id=action_id, status=status)

    async def execute(self, c, key, action_id, execution, hangup):
        domain, service = execution["service"].split(".")
        target = {"entity_id": execution["entity_id"]} if "entity_id" in execution else None
        try:
            data = execution.get("data", {}).copy()
            if domain == "script" and service == "turn_on" and target:
                if self.hass.states.get(target["entity_id"]) is None:
                    raise ValueError
                if data and "variables" not in data:
                    data = {"variables": data}
            await self.hass.services.async_call(domain, service, data, target=target, blocking=True)
        except Exception:
            # Service exceptions may include private parameters.
            self.emit(c, "action_failed", key, action_id=action_id)
            self.action_result(c, key, action_id, "failed")
            return
        self.action_result(c, key, action_id, "sent")
        if hangup:
            self.end(c, "action")

    def signal(self, key, m):
        kind = m["type"]
        if m["v"] != 1 or not isinstance(m["ts_ms"], int):
            raise ValueError
        cid = m["call_id"]
        if kind == "ping":
            return self.send(key, "pong")
        if kind == "pong":
            return
        if kind == "hello" and key in self.devices:
            self.devices[key]["mode"] = "LAN" if m.get("mode") == "LAN" else "WAN"
            self.changed()
            return
        if kind == "history.get" and key in self.devices:
            self.send(key, "history", recent=self.recent(key))
            return
        if kind == "test" and key in self.devices:
            self.test_wake(key)
            return
        if kind == "call.start":
            args = (
                m["data"]
                if key.startswith("panel:")
                else {"target_device": m["data"]["target_device"]}
            )
            self.start(args, key, plain=key in self.devices)
            return
        c = self.calls[cid]
        if (
            kind == "call.join"
            and key.startswith("panel:")
            and not c.caller
            and not c.camera_audio
            and c.fields["audio_mode"] == "two_way"
        ):
            if c.winner:
                asyncio.get_running_loop().call_later(12, self.check_audio, c, key)
            c.caller = key
            self.invite(c, key)
            return
        if key not in c.members():
            raise ValueError
        if kind == "call.hangup":
            self.end(c, "error" if m.get("reason") == "error" else "remote_hangup")
        elif kind == "audio.stats" and c.winner:
            rtt = int(m["rtt_ms"])
            if 0 <= rtt <= 60000 and len(c.rtts) < 5000:
                c.rtts.append(rtt)
        elif key not in c.targets:
            raise ValueError
        elif kind == "call.action":
            action = next((a for a in c.fields["actions"] if a["id"] == m["action_id"]), None)
            if not action:
                raise ValueError
            c.action = action["id"]
            hangup = action.get("hangup") or m.get("hangup") is True
            if execution := c.executions.get(c.action):
                if c.action in c.pressed:
                    self.action_result(c, key, c.action, "duplicate")
                    return
                c.pressed.add(c.action)
                self.hass.async_create_task(self.execute(c, key, c.action, execution, hangup))
            else:
                self.action_result(c, key, c.action, "event")
            self.emit(c, "action_pressed", key, action_id=c.action)
            if hangup and not execution:
                self.end(c, "action")
        elif c.winner:
            raise ValueError
        elif kind == "call.ringing":
            if key not in c.wake:
                latency = round(1000 * (time() - c.created))
                self.devices[key]["wake_ms"] = c.wake[key] = latency
                self.emit(c, "call_ringing", key, wake_ms=latency)
                self.send(key, "wake.stats", cid, wake_ms=latency)
        elif kind in ("call.reject", "call.busy"):
            self.reject(c, key, "declined" if kind == "call.reject" else "busy")
        elif kind == "call.accept":
            if (
                c.fields["audio_mode"] != "two_way"
                or m["codec"] not in (self.settings["codec"], "pcm16")
                or m["sample_rate"] != 16000
                or m["frame_ms"] != 20
            ):
                raise ValueError
            c.winner = key
            c.codec = m["codec"]
            if c.timer:
                c.timer.cancel()
            c.timer = asyncio.get_running_loop().call_later(
                self.settings["max_duration_s"], self.end, c, "timeout"
            )
            for other in c.targets - {key}:
                self.send(other, "call.answered_elsewhere", cid, reason="answered_elsewhere")
                self.record(c, other, "answered_elsewhere")
                c.tokens.pop(other, None)
            c.targets = {key}
            for member in c.members():
                self.invite(c, member)
            self.emit(c, "call_answered", key)
            for member in c.members():
                asyncio.get_running_loop().call_later(12, self.check_audio, c, member)
        else:
            raise ValueError

    def check_audio(self, c, key):
        if c.camera_audio and key == c.caller:
            return
        if c.id in self.calls and key not in c.media:
            self.end(c, "error")

    def disconnect(self, key):
        if key in self.sockets:
            return
        for c in list(self.calls.values()):
            if key in c.members() and (c.winner or key == c.caller):
                self.end(c, "error")

    def revoke(self, key):
        if key not in self.devices:
            raise KeyError
        for c in list(self.calls.values()):
            if key in c.members():
                self.end(c)
        if ws := self.sockets.pop(key, None):
            self.hass.async_create_task(ws.close(code=4003))
        del self.devices[key]
        self.changed()
