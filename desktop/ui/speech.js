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
  cloud = false; // a voice that comes in pieces, from desktop/main/speech.js
  sources = new Set();
  until = 0;
  asked = 0;
  line = {}; // what is still to be said; another one after hush()
  /** Say it; resolves when it is said or cut off. One after the other. */
  async say(text, onWord) {
    if (!this.cloud) return this.system(text, onWord);
    const { line } = this;
    // The next sentence is fetched while this one can still be heard.
    const fetched = (line.fetched ?? Promise.resolve(true)).then(() => {
      if (line !== this.line) return true;
      this.id = ++this.asked;
      return eco.invoke("speak", { id: this.id, text });
    });
    line.fetched = fetched.catch(() => false);
    const ok = await line.fetched;
    if (line !== this.line) return;
    await this.played(line);
    if (!ok && line === this.line) await this.system(text, onWord);
  }
  async played(line) {
    while (line === this.line && this.context && this.until > this.context.currentTime) await new Promise((ok) => setTimeout(ok, 25));
  }
  piece({ id, pcm }) {
    if (id === this.id) this.play(pcm);
  }
  /** How loud it is now, 0 to 1; null when nobody can tell. */
  get level() {
    if (!this.sources.size) return null;
    this.meter.getFloatTimeDomainData(this.wave);
    return Math.max(...this.wave.map(Math.abs));
  }
  /** Quieter while the user may be about to say something. */
  duck(yes) {
    if (this.ducked === (this.ducked = yes) || !this.gain) return;
    this.gain.gain.setTargetAtTime(yes ? 0.25 : 1, this.context.currentTime, yes ? 0.03 : 0.12);
  }
  /** With a voice of this computer. */
  system(text, onWord) {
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
    if (!this.gain) {
      this.gain = c.createGain();
      this.meter = c.createAnalyser();
      this.meter.fftSize = 1024;
      this.wave = new Float32Array(1024);
      this.gain.connect(this.meter).connect(c.destination);
    }
    const pcm = new Int16Array(bytes.buffer, bytes.byteOffset, bytes.byteLength >> 1);
    if (!pcm.length) return 0;
    const buffer = c.createBuffer(1, pcm.length, RATE);
    const out = buffer.getChannelData(0);
    let peak = 0;
    for (let i = 0; i < pcm.length; i++) peak = Math.max(peak, Math.abs((out[i] = pcm[i] / 32768)));
    const source = c.createBufferSource();
    source.buffer = buffer;
    source.connect(this.gain);
    this.until = Math.max(this.until, c.currentTime + 0.03);
    source.start(this.until);
    this.until += buffer.duration;
    this.sources.add(source);
    source.onended = () => this.sources.delete(source);
    return peak;
  }
  hush() {
    speechSynthesis.cancel();
    if (this.cloud) eco.send("hush");
    this.line = {};
    this.id = null;
    this.duck(false);
    for (const s of this.sources) s.stop();
    this.sources.clear();
    this.until = 0;
  }
}
