// Microphone samples as 16-bit PCM, 40 ms at a time.
const CHUNK = 960;

registerProcessor("pcm", class extends AudioWorkletProcessor {
  buffer = new Int16Array(CHUNK);
  filled = 0;
  peak = 0;
  process([[samples]]) {
    for (const s of samples ?? []) {
      this.peak = Math.max(this.peak, Math.abs(s));
      this.buffer[this.filled++] = Math.max(-1, Math.min(1, s)) * 32767;
      if (this.filled < CHUNK) continue;
      this.port.postMessage({ pcm: this.buffer.slice().buffer, peak: this.peak });
      this.filled = this.peak = 0;
    }
    return true;
  }
});
