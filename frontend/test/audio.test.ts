import test from "node:test";
import assert from "node:assert/strict";
import { createEncoder, createDecoder } from "libopus-wasm";
import { Jitter } from "../src/audio/jitter";

test("wrap, startup threshold, loss and burst recovery", () => {
  const j = new Jitter(60),
    p = new Uint8Array([9]);
  j.push(65535, p, 0);
  j.push(0, p, 20);
  assert.equal(j.pull(), undefined);
  j.push(1, p, 40);
  assert.equal(j.pull(), p);
  j.push(3, p, 80);
  assert.equal(j.dropped, 1);
  j.pull();
  j.pull();
  assert.equal(j.pull()?.length, 0);
  for (let i = 4; i < 90; i++) j.push(i, p, 200);
  assert.ok(j.buffer <= 160 && j.dropped > 1 && j.target <= 120);
});
test("raw mono Opus round trip and concealment", async () => {
  const options = { channels: 1, sampleRate: 16000 } as const;
  const enc = await createEncoder({
    ...options,
    bitrate: 24000,
    frameSize: 320,
  });
  const dec = await createDecoder({ ...options, maxFrameSize: 320 });
  const packet = enc.encodeFloat(new Float32Array(320));
  assert.equal(dec.decodeFloat(packet).length, 320);
  assert.equal(dec.decodePacketLossFloat(320).length, 320);
  enc.free();
  dec.free();
});
