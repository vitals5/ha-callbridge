import { createDecoder, createEncoder } from "libopus-wasm";
import { Jitter } from "./jitter";
export type Session = {
  call_id: string;
  audio_token: string;
  relay_base_url: string;
  codec: string;
  jitter_ms: number;
};
export const endpoint = (path: string, base = location.origin) =>
  base.replace(/^http/, "ws") + "/api/callbridge/ws/" + path;
export const envelope = (type: string, call_id = "", fields: object = {}) =>
  JSON.stringify({ ...fields, type, v: 1, call_id, ts_ms: Date.now() });
function rms(frame: Float32Array) {
  return Math.sqrt(frame.reduce((n, x) => n + x * x, 0) / frame.length);
}
export class Duplex {
  context = new AudioContext({ sampleRate: 16000, latencyHint: "interactive" });
  stream?: MediaStream;
  gain = this.context.createGain();
  socket?: WebSocket;
  free = () => {};
  muted = false;
  ptt = false;
  held = false;
  stopped = false;
  levels = [0, 0];
  rtt = 0;
  jitter = new Jitter(80);
  async prepare() {
    await this.context.resume();
    await this.context.audioWorklet.addModule("/callbridge-assets/voice.js");
    this.stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
        channelCount: 1,
      },
    });
    if (this.stopped) this.close();
  }
  async start(c: Session, failed: () => void) {
    const opts = { sampleRate: 16000, channels: 1 } as const;
    const codec = c.codec === "opus" ? 1 : 2;
    const enc =
      codec === 1
        ? await createEncoder({ ...opts, bitrate: 24000, frameSize: 320 })
        : null;
    const dec =
      codec === 1 ? await createDecoder({ ...opts, maxFrameSize: 320 }) : null;
    this.free = () => {
      enc?.free();
      dec?.free();
    };
    if (this.stopped) {
      this.free();
      return;
    }
    const jitter = (this.jitter = new Jitter(c.jitter_ms));
    const ws = (this.socket = new WebSocket(
      endpoint("audio/" + c.call_id, c.relay_base_url || location.origin),
    ));
    ws.binaryType = "arraybuffer";
    const node = new AudioWorkletNode(this.context, "voice", {
      outputChannelCount: [1],
    });
    ws.onopen = () => {
      ws.send(envelope("auth", c.call_id, { token: c.audio_token }));
      this.context.createMediaStreamSource(this.stream!).connect(node);
      node.connect(this.gain).connect(this.context.destination);
    };
    ws.onclose = () => {
      if (!this.stopped) failed();
    };
    let seq = 0,
      probe = 0;
    const start = performance.now();
    const frame = (type: number, payload: Uint8Array = new Uint8Array()) => {
      const buf = new ArrayBuffer(payload.length + 12),
        view = new DataView(buf);
      const muted = this.muted || (this.ptt && !this.held);
      new Uint8Array(buf).set([
        1,
        type,
        codec,
        +this.ptt + 2 * +muted + 4 * +this.muted,
      ]);
      view.setUint16(4, type === 1 ? seq++ : 0);
      view.setUint32(6, performance.now() - start);
      view.setUint16(10, payload.length);
      new Uint8Array(buf, 12).set(payload);
      return buf;
    };
    ws.onmessage = ({ data }) => {
      if (!(data instanceof ArrayBuffer) || data.byteLength < 12) return;
      const v = new DataView(data);
      if (
        v.getUint8(0) !== 1 ||
        v.getUint8(2) !== codec ||
        v.getUint16(10) !== data.byteLength - 12
      )
        return;
      if (v.getUint8(1) === 1)
        jitter.push(
          v.getUint16(4),
          new Uint8Array(data, 12),
          performance.now(),
        );
      if (v.getUint8(1) === 4)
        this.rtt = Math.round(performance.now() - start - v.getUint32(6));
    };
    node.port.onmessage = ({ data: mic }: { data: Float32Array }) => {
      if (ws.readyState !== 1 || this.stopped) return;
      if (this.muted || (this.ptt && !this.held)) mic.fill(0);
      this.levels[0] = rms(mic);
      if (ws.bufferedAmount < (codec === 1 ? 512 : 4096)) {
        const encoded = enc
          ? enc.encodeFloat(mic)
          : new Uint8Array(
              Int16Array.from(mic, (x) =>
                Math.max(-32768, Math.min(32767, Math.round(x * 32767))),
              ).buffer,
            );
        ws.send(frame(1, encoded));
      } else {
        jitter.dropped++;
        seq++;
      }
      if (++probe % 150 === 1) ws.send(frame(3));
      const packet = jitter.pull();
      if (!packet) {
        this.levels[1] = 0;
        return;
      }
      let audio = new Float32Array(320) as Float32Array;
      try {
        if (dec)
          audio = packet.length
            ? dec.decodeFloat(packet, { frameSize: 320 })
            : dec.decodePacketLossFloat(320);
        else if (packet.length === 640)
          audio = Float32Array.from(
            new Int16Array(packet.buffer, packet.byteOffset, 320),
            (x) => x / 32768,
          );
      } catch {
        jitter.dropped++;
      }
      this.levels[1] = rms(audio);
      node.port.postMessage(audio);
    };
  }
  stats() {
    return {
      rtt_ms: this.rtt,
      jitter_ms: Math.round(this.jitter.variation),
      buffer_ms: this.jitter.buffer,
      dropped_frames: this.jitter.dropped,
    };
  }
  close() {
    this.stopped = true;
    this.stream?.getTracks().forEach((t) => t.stop());
    this.socket?.close();
    if (this.context.state !== "closed") void this.context.close();
    this.free();
    this.free = () => {};
  }
}
