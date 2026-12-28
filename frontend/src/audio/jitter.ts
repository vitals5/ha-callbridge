export class Jitter {
  queue: Uint8Array[] = [];
  dropped = 0;
  variation = 0;
  private last = -1;
  private seq = -1;
  private playing = false;
  constructor(readonly base: number) {}
  get buffer() {
    return this.queue.length * 20;
  }
  get target() {
    return Math.min(120, Math.max(60, this.base + 2 * this.variation));
  }
  push(seq: number, data: Uint8Array, now: number) {
    if (this.last >= 0)
      this.variation += (Math.abs(now - this.last - 20) - this.variation) / 16;
    this.last = now;
    if (this.seq >= 0) {
      const lost = (seq - this.seq - 1) & 65535;
      if (lost > 32767) return;
      this.dropped += lost;
      for (let j = 0; j < Math.min(3, lost); j++)
        this.queue.push(new Uint8Array());
    }
    this.seq = seq;
    this.queue.push(data);
    while (this.buffer > this.target + 40) {
      this.queue.shift();
      this.dropped++;
    }
  }
  pull() {
    if (!this.playing && this.buffer < this.target) return;
    this.playing = !!this.queue.length;
    if (!this.playing) this.dropped++;
    return this.queue.shift() ?? new Uint8Array();
  }
}
