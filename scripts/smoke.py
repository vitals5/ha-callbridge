"""Exercise a disposable HA instance with a test notification service."""

import asyncio
import os
import struct
import time
from urllib.parse import parse_qs, urlsplit

from aiohttp import ClientSession


async def run():
    base = os.environ["HA_URL"] + "/api/callbridge"
    auth = {"Authorization": "Bearer " + os.environ["HA_TOKEN"]}
    async with ClientSession() as session:

        async def post(path, **data):
            async with session.post(base + path, headers=auth, json=data) as r:
                r.raise_for_status()
                return await r.json()

        async def pair(name):
            result = await post(
                "/control",
                op="pair",
                name=name,
                notify="notify.mobile_app_test",
                origin="https://localhost",
            )
            code = parse_qs(urlsplit(result["link"]).query)["code"][0]
            d = await post("/pair/exchange", code=code)
            async with session.post(base + "/pair/exchange", json={"code": code}) as r:
                assert r.status == 403
            return d

        async def signal(d):
            ws = await session.ws_connect(
                base + "/ws/signal", headers={"Authorization": "Bearer " + d["token"]}
            )
            assert (await ws.receive_json())["type"] == "ready"
            return ws

        async def send(ws, kind, cid="", **fields):
            await ws.send_json(
                dict(v=1, type=kind, call_id=cid, ts_ms=int(time.time() * 1000), **fields)
            )

        one, two = await pair("A"), await pair("B")
        try:
            a, b = await signal(one), await signal(two)
            ticket = await post("/control", op="ticket")
            panel = await session.ws_connect(base + "/ws/signal")
            await send(panel, "auth", token=ticket["ticket"])
            assert (await panel.receive_json())["type"] == "ready"
            await send(
                panel,
                "call.start",
                data=dict(target_device=[one["device_id"], two["device_id"]], profile="door"),
            )
            invite = await panel.receive_json()
            cid = invite["call_id"]
            assert (await a.receive_json())["call_id"] == cid
            loser = await b.receive_json()
            await send(a, "call.ringing", cid)
            assert (await a.receive_json())["type"] == "wake.stats"
            await send(a, "call.accept", cid, codec="pcm16", sample_rate=16000, frame_ms=20)
            assert (await b.receive_json())["type"] == "call.answered_elsewhere"
            answer = await a.receive_json()
            assert answer["type"] == (await panel.receive_json())["type"] == "call.active"

            async def audio(m):
                ws = await session.ws_connect(base + "/ws/audio/" + cid)
                await ws.send_json({"token": m["audio_token"]})
                return ws

            invalid = await audio(loser)
            assert (await invalid.receive()).data == 4003
            x, y = await audio(answer), await audio(invite)
            probe = struct.pack(">BBBBHIH", 1, 3, 2, 0, 0, 0, 0)
            for sock in (x, y):
                await sock.send_bytes(probe)
                assert (await sock.receive_bytes())[1] == 4
            packet = struct.pack(">BBBBHIH", 1, 1, 2, 0, 1, 20, 640) + bytes(640)
            for src, dst in [(x, y), (y, x)]:
                await src.send_bytes(packet)
                assert await dst.receive_bytes() == packet
            await send(a, "call.action", cid, action_id="unlock")
            assert (await panel.receive_json())["type"] == "call.hangup"
            assert (await post("/control", op="state"))["history"][-1]["action"] == "unlock"
            for sock in (x, y, a, b, panel):
                await sock.close()
        finally:
            for d in (one, two):
                async with session.delete(
                    base + "/devices", params={"device_id": d["device_id"]}, headers=auth
                ) as r:
                    r.raise_for_status()
        print("CallBridge smoke test passed")


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(run(), 20))
