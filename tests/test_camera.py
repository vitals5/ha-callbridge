"""Loop a simulated phone through an independent local camera peer."""

import asyncio
import math
import struct
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from aiortc import (
    AudioStreamTrack,
    RTCConfiguration,
    RTCPeerConnection,
    RTCSessionDescription,
    VideoStreamTrack,
)
from homeassistant.components.camera import WebRTCAnswer

from custom_components.callbridge.audio_bridge import parse
from custom_components.callbridge.camera_peer import CameraSession, Downlink, Microphone


class Tone(AudioStreamTrack):
    def __init__(self, frequency):
        super().__init__()
        self.frequency = frequency

    async def recv(self):
        frame = await super().recv()
        samples = (
            int(9000 * math.sin(2 * math.pi * i * self.frequency / frame.sample_rate))
            for i in range(frame.samples)
        )
        frame.planes[0].update(struct.pack(f"<{frame.samples}h", *samples))
        return frame


@pytest.mark.parametrize("codec", ["pcm16", "opus"])
async def test_two_way_camera(codec):
    peer = RTCPeerConnection(RTCConfiguration(iceServers=[]))
    hass = SimpleNamespace(
        async_add_executor_job=asyncio.to_thread,
        async_create_background_task=lambda coro, name: asyncio.create_task(coro),
    )

    async def answer(sdp, session_id, callback):
        await peer.setRemoteDescription(RTCSessionDescription(type="offer", sdp=sdp))
        peer.addTrack(Tone(400))
        peer.addTrack(VideoStreamTrack())
        await peer.setLocalDescription(await peer.createAnswer())
        callback(WebRTCAnswer(peer.localDescription.sdp))

    camera = SimpleNamespace(async_handle_async_webrtc_offer=answer, close_webrtc_session=Mock())
    statuses = []
    speaker = Microphone(codec)

    async def receive(packet):
        assert parse(packet, codec) == 1
        speaker.push(packet)

    session = CameraSession(hass, "camera.test", codec, receive, statuses.append)

    async def phone():
        mic = Tone(800)
        output = Downlink(codec)
        while True:
            for packet in output.packets(await mic.recv()):
                session.send(packet)

    task = asyncio.create_task(phone())
    with patch(
        "custom_components.callbridge.camera_peer.get_camera_from_entity_id", return_value=camera
    ):
        session.start()
        try:
            async with asyncio.timeout(12):
                await session.audio_received.wait()
                assert statuses == ["duplex"]
                sink = next(
                    r.track for r in peer.getReceivers() if r.track and r.track.kind == "audio"
                )
                for track, frequency in [(sink, 800), (speaker, 400)]:
                    for _ in range(8):
                        frame = await track.recv()
                    channels = len(frame.layout.channels)
                    samples = memoryview(frame.planes[0]).cast("h")[
                        : frame.samples * channels : channels
                    ]
                    assert max(samples) > 1000
                    edges = sum(a <= 0 < b for a, b in zip(samples, samples[1:], strict=False))
                    assert abs(edges * frame.sample_rate / frame.samples - frequency) < 120
                while not session.latest:
                    await asyncio.sleep(0.05)
                assert session.latest.startswith(b"\xff\xd8")
        finally:
            task.cancel()
            session.stop()
            await asyncio.gather(task, session.task, return_exceptions=True)
            await peer.close()
    camera.close_webrtc_session.assert_called_once_with(session.session)
    assert session.latest is None and session.mic is None


async def test_no_camera_status():
    status = Mock()
    session = CameraSession(Mock(), "camera.none", "opus", None, status)
    with patch(
        "custom_components.callbridge.camera_peer.get_camera_from_entity_id",
        side_effect=ValueError("private"),
    ):
        await session.run()
    status.assert_called_once_with("unavailable")


@pytest.mark.parametrize("video_only", [False, True])
async def test_provider_media_directions(video_only):
    from aiortc.sdp import SessionDescription

    offers = []

    async def offer(sdp, session_id, callback):
        offers.append([(m.kind, m.direction) for m in SessionDescription.parse(sdp).media])
        raise ValueError

    camera = SimpleNamespace(
        webrtc_provider=SimpleNamespace(domain="go2rtc"),
        async_handle_async_webrtc_offer=offer,
        close_webrtc_session=Mock(),
    )
    session = CameraSession(Mock(), "camera.front", "pcm16", None, Mock(), video_only=video_only)
    with patch(
        "custom_components.callbridge.camera_peer.get_camera_from_entity_id", return_value=camera
    ):
        await session.run()
    audio = [] if video_only else [("audio", "recvonly"), ("audio", "sendonly")]
    assert offers == [[*audio, ("video", "recvonly")]]
