class Voice extends AudioWorkletProcessor {
  constructor() {
    super();
    this.queue = [];
    this.frame = new Float32Array(320);
    this.cursor = 0;
    this.pos = 0;
    this.port.onmessage = ({ data }) => {
      if (this.queue.length > 3) {
        this.queue.shift();
        this.pos = 0;
      }
      this.queue.push(data);
    };
  }
  process(inputs, outputs) {
    const mic = inputs[0]?.[0],
      out = outputs[0][0];
    for (let i = 0; i < out.length; i++) {
      if (this.queue.length) {
        out[i] = this.queue[0][this.pos++];
        if (this.pos === 320) {
          this.pos = 0;
          this.queue.shift();
        }
      }
      this.frame[this.cursor++] = mic?.[i] ?? 0;
      if (this.cursor === 320) {
        this.port.postMessage(this.frame);
        this.cursor = 0;
      }
    }
    return true;
  }
}
registerProcessor("voice", Voice);
