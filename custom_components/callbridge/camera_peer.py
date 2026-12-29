"""Connect a phone's WSS audio to the camera's local HA media session."""

import asyncio
from contextlib import suppress
from fractions import Fraction
from io import BytesIO
from secrets import token_urlsafe
from time import monotonic

import av
from aiortc import (
    AudioStreamTrack,
    RTCBundlePolicy,
    RTCConfiguration,
    RTCPeerConnection,
    RTCSessionDescription,
)
from aiortc.sdp import candidate_from_sdp
from homeassistant.components.camera import (
    WebRTCAnswer,
    WebRTCCandidate,
    WebRTCError,
    get_camera_from_entity_id,
)

from .audio_bridge import HEADER


class Microphone(AudioStreamTrack):
    """Bound the microphone queue while the camera negotiates audio."""

    def __init__(self, codec):
        super().__init__()
        self.frames: asyncio.Queue[bytes] = asyncio.Queue(5)
        self.decoder = None
        self.pts = 0
        if codec == "opus":
            self.decoder = av.CodecContext.create("libopus", "r")
            self.decoder.format = "s16"
            self.decoder.layout = "mono"

    def push(self, packet):
        if self.frames.full():
            self.frames.get_nowait()
        self.frames.put_nowait(packet[12:])

    async def recv(self):
        data = await self.frames.get()
        if self.decoder:
            frame = self.decoder.decode(av.Packet(data))[0]
        else:
            frame = av.AudioFrame(format="s16", layout="mono", samples=320)
            frame.planes[0].update(data)
            frame.sample_rate = 16000
        frame.time_base = Fraction(1, frame.sample_rate)
        frame.pts = self.pts
        self.pts += frame.samples
        return frame


class Downlink:
    def __init__(self, codec):
        self.encoder = None
        self.seq = 0
        self.resampler = av.AudioResampler(format="s16", layout="mono", rate=16000, frame_size=320)
        if codec == "opus":
            self.encoder = av.CodecContext.create("libopus", "w")
            self.encoder.format = "s16"
            self.encoder.layout = "mono"
            self.encoder.sample_rate = 16000
            self.encoder.time_base = Fraction(1, 16000)
            self.encoder.bit_rate = 24000

    def packets(self, frame):
        for chunk in self.resampler.resample(frame):
            chunk.pts = None
            if self.encoder:
                payloads = [bytes(packet) for packet in self.encoder.encode(chunk)]
            else:
                payloads = [bytes(chunk.planes[0])[:640]]
            for payload in payloads:
                yield (
                    HEADER.pack(
                        1,
                        1,
                        1 if self.encoder else 2,
                        0,
                        self.seq % 65536,
                        self.seq * 20 % 2**32,
                        len(payload),
                    )
                    + payload
                )
                self.seq += 1


def jpeg(frame):
    width = min(frame.width, 960)
    image = frame.reformat(
        width=width, height=max(1, round(width * frame.height / frame.width)), format="rgb24"
    )
    output = BytesIO()
    image.to_image().save(output, format="JPEG", quality=75)
    return output.getvalue()


class CameraSession:
    def __init__(self, hass, entity_id, codec, send_packet, status, *, video_only=False):
        self.video_only = video_only
        self.hass = hass
        self.entity_id = entity_id
        self.codec = codec
        self.send_packet = send_packet
        self.status = status
        self.latest = None
        self.task = None
        self.mic = None
        self.session = token_urlsafe(16)
        self.audio_received = asyncio.Event()

    def start(self):
        self.task = self.hass.async_create_background_task(self.run(), "CallBridge camera")

    def send(self, packet):
        if self.mic:
            self.mic.push(packet)

    def stop(self):
        if self.task:
            self.task.cancel()

    async def audio(self, track, transceiver):
        link = Downlink(self.codec)
        while True:
            frame = await track.recv()
            for packet in link.packets(frame):
                async with asyncio.timeout(0.5):
                    await self.send_packet(packet)
                if not self.audio_received.is_set():
                    self.audio_received.set()
                    self.status(
                        "duplex"
                        if transceiver.currentDirection in ("sendrecv", "sendonly")
                        else "listen"
                    )

    async def video(self, track):
        next_frame = 0.0
        while True:
            frame = await track.recv()
            if monotonic() >= next_frame:
                next_frame = monotonic() + 0.125
                self.latest = await self.hass.async_add_executor_job(jpeg, frame)

    async def candidate(self, pc, line, index):
        if not line:
            return
        candidate = candidate_from_sdp(line.removeprefix("candidate:"))
        if candidate.protocol.lower() == "udp" and candidate.type == "host":
            candidate.sdpMLineIndex = index or 0
            await pc.addIceCandidate(candidate)

    async def run(self):
        camera = None
        pc = None
        try:
            camera = get_camera_from_entity_id(self.hass, self.entity_id)
            pc = RTCPeerConnection(
                RTCConfiguration(iceServers=[], bundlePolicy=RTCBundlePolicy.MAX_BUNDLE)
            )
            # A single sendrecv m-line can force the RTSP backchannel codec
            # onto the camera downlink. Negotiate each direction separately.
            provider = getattr(camera, "webrtc_provider", None)
            if not self.video_only:
                self.mic = Microphone(self.codec)
                if getattr(provider, "domain", None) == "go2rtc":
                    pc.addTransceiver("audio", direction="recvonly")
                    transceiver = pc.addTransceiver(self.mic, direction="sendonly")
                else:
                    transceiver = pc.addTransceiver(self.mic, direction="sendrecv")
            pc.addTransceiver("video", direction="recvonly")
            messages: asyncio.Queue = asyncio.Queue()
            async with asyncio.TaskGroup() as tasks:

                @pc.on("track")
                def receive(track):
                    if track.kind == "audio" and not self.video_only:
                        tasks.create_task(self.audio(track, transceiver))
                    elif track.kind == "video":
                        tasks.create_task(self.video(track))

                @pc.on("connectionstatechange")
                def state():
                    if pc.connectionState == "failed":
                        messages.put_nowait(None)

                async with asyncio.timeout(12):
                    await pc.setLocalDescription(await pc.createOffer())
                    await camera.async_handle_async_webrtc_offer(
                        pc.localDescription.sdp, self.session, messages.put_nowait
                    )
                    pending = []
                    while True:
                        msg = await messages.get()
                        if isinstance(msg, WebRTCAnswer):
                            await pc.setRemoteDescription(
                                RTCSessionDescription(sdp=msg.answer, type="answer")
                            )
                            break
                        if not isinstance(msg, WebRTCCandidate):
                            raise ValueError
                        pending.append(msg)
                    for msg in pending:
                        messages.put_nowait(msg)

                async def watchdog():
                    try:
                        async with asyncio.timeout(12):
                            await self.audio_received.wait()
                    except TimeoutError:
                        self.status("unavailable")

                if not self.video_only:
                    tasks.create_task(watchdog())
                while True:
                    msg = await messages.get()
                    if msg is None or isinstance(msg, WebRTCError):
                        raise ValueError
                    if isinstance(msg, WebRTCCandidate):
                        await self.candidate(
                            pc,
                            msg.candidate.candidate,
                            getattr(msg.candidate, "sdp_m_line_index", 0),
                        )
        except Exception:
            # Provider errors can contain private stream URLs and credentials.
            self.status("unavailable")
        finally:
            if self.mic:
                self.mic.stop()
                self.mic = None
            self.latest = None
            if camera is not None:
                with suppress(Exception):
                    camera.close_webrtc_session(self.session)
            if pc:
                await pc.close()
