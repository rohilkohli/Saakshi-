// AudioWorklet: collects microphone samples into ~30 ms chunks (Google advises 20 to 40 ms for the Live API) and reports their level.
// Structure adapted from Google's Apache-2.0 plain-js-python-sdk-demo-app (see NOTICE); chunk size and level reporting are ours.
class PCMProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.chunk = Math.round(sampleRate * 0.03);
    this.buf = new Float32Array(this.chunk);
    this.n = 0;
  }
  process(inputs) {
    const input = inputs[0];
    if (!input || !input[0]) return true;
    const ch = input[0];
    for (let i = 0; i < ch.length; i++) {
      this.buf[this.n++] = ch[i];
      if (this.n === this.chunk) {
        let sum = 0;
        for (let k = 0; k < this.chunk; k++) sum += this.buf[k] * this.buf[k];
        this.port.postMessage({ samples: this.buf.slice(0), rms: Math.sqrt(sum / this.chunk), rate: sampleRate });
        this.n = 0;
      }
    }
    return true;
  }
}
registerProcessor('pcm-processor', PCMProcessor);
