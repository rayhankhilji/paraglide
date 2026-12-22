// The microphone, and Paraglide's voice.
const RATE = 24000;

export class Mic {
  /** heard({ pcm, peak }) every 40 ms. False when the microphone is off limits. */
  async open(heard) {
    const mine = (this.mine = {});
    const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } }).catch(() => null);
    if (!stream) return false;
    const context = new AudioContext({ sampleRate: RATE });
    const close = () => {
      for (const t of stream.getTracks()) t.stop();
      context.close();
    };
    if (mine !== this.mine) return close(), true;
    this.close = () => {
      this.mine = null;
      close();
      this.close = () => (this.mine = null);
    };
    await context.audioWorklet.addModule("pcm.js");
    if (mine !== this.mine) return true;
    const node = new AudioWorkletNode(context, "pcm");
    node.port.onmessage = ({ data }) => mine === this.mine && heard(data);
    context.createMediaStreamSource(stream).connect(node);
    return true;
  }
  close = () => (this.mine = null);
}

/** Good voices first: macOS keeps its best ones under these names. */
const GOOD = [/premium/i, /enhanced/i, /siri/i, /^(ava|zoe|evan|nathan|samantha)\b/i];

/** The voices that speak the user's language, the best first. */
export function voices() {
  const rank = (v) => (GOOD.findIndex((g) => g.test(v.name)) + GOOD.length + 1) % (GOOD.length + 1) * 2 + !v.default;
  return speechSynthesis.getVoices().filter((v) => v.lang.slice(0, 2) === navigator.language.slice(0, 2)).sort((a, b) => rank(a) - rank(b));
}

/** Two soft notes: up when it begins or is done, down when it leaves. */
let bell;
export function chime(up) {
  const c = (bell ??= new AudioContext());
  (up ? [660, 990] : [880, 587]).forEach((hz, i) => {
    const [tone, gain, at] = [c.createOscillator(), c.createGain(), c.currentTime + 0.01 + i * 0.085];
    tone.frequency.value = hz;
    gain.gain.setValueAtTime(0, at);
    gain.gain.linearRampToValueAtTime(0.07, at + 0.012);
    gain.gain.exponentialRampToValueAtTime(0.0001, at + 0.26);
    tone.connect(gain).connect(c.destination);
    tone.start(at);
    tone.stop(at + 0.3);
  });
}

export class Speaker {
  name = "";
  rate = 1.1;
  sources = new Set();
  until = 0;
  /** Say it with the system's voice; resolves when it is said or cut off. */
  say(text, onWord) {
    return new Promise((done) => {
      const u = new SpeechSynthesisUtterance(text);
      this.current = u; // or it can be collected mid-sentence, and never end
      const all = voices();
      u.voice = all.find((v) => v.name === this.name) ?? all[0] ?? null;
      u.rate = this.rate;
      u.onboundary = onWord;
      u.onend = u.onerror = () => done();
      speechSynthesis.speak(u);
    });
  }
  /** Live audio, PCM16, one piece after the other. Returns how loud it is. */
  play(bytes) {
    const c = (this.context ??= new AudioContext({ sampleRate: RATE }));
    const pcm = new Int16Array(bytes.buffer, bytes.byteOffset, bytes.byteLength >> 1);
    if (!pcm.length) return 0;
    const buffer = c.createBuffer(1, pcm.length, RATE);
    const out = buffer.getChannelData(0);
    let peak = 0;
    for (let i = 0; i < pcm.length; i++) peak = Math.max(peak, Math.abs((out[i] = pcm[i] / 32768)));
    const source = c.createBufferSource();
    source.buffer = buffer;
    source.connect(c.destination);
    this.until = Math.max(this.until, c.currentTime + 0.03);
    source.start(this.until);
    this.until += buffer.duration;
    this.sources.add(source);
    source.onended = () => this.sources.delete(source);
    return peak;
  }
  hush() {
    speechSynthesis.cancel();
    for (const s of this.sources) s.stop();
    this.sources.clear();
    this.until = 0;
  }
}
