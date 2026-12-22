// Speech over the model's own key: words from sound within a fifth of a
// second, and a voice that sounds like a person. No Mac needed.
const API = "https://openrouter.ai/api/v1/audio";
export const SPEECH = {
  openrouter: {
    hears: ["assemblyai/universal-3-6-pro", "cohere/transcribe-2-nano"], // the second one when the first is late
    speaks: "elevenlabs/eleven-flash-v2.5",
    voices: { sarah: "Sarah", alice: "Alice", bella: "Bella", george: "George", adam: "Adam", bill: "Bill" },
  },
};

const IN = 24_000; // the microphone
const RATE = 16_000; // what recognizers want
const FRAME_MS = 40;
const QUIET_MS = 160; // a breath: what was said so far is worth writing down
const EVERY_MS = 450;
const GUESS_MS = 560;
const BEFORE_MS = 520; // kept from before the first loud moment
const LATE_MS = 700;
const LONGEST_S = 90;
const NAMES = 100; // of the people and places they may say: spelled right, not by ear

/** 24 kHz to 16 kHz, each two from three. */
function slower(pcm) {
  const out = new Int16Array(Math.floor(pcm.length / 3) * 2);
  for (let i = 0, o = 0; i + 2 < pcm.length; i += 3) {
    out[o++] = (pcm[i] * 3 + pcm[i + 1]) >> 2;
    out[o++] = (pcm[i + 1] + pcm[i + 2] * 3) >> 2;
  }
  return out;
}

export function wav(chunks, rate = RATE) {
  const size = chunks.reduce((n, c) => n + c.byteLength, 0);
  const head = Buffer.alloc(44);
  head.write("RIFF", 0), head.writeUInt32LE(36 + size, 4), head.write("WAVEfmt ", 8), head.writeUInt32LE(16, 16);
  head.writeUInt16LE(1, 20), head.writeUInt16LE(1, 22), head.writeUInt32LE(rate, 24), head.writeUInt32LE(rate * 2, 28);
  head.writeUInt16LE(2, 32), head.writeUInt16LE(16, 34), head.write("data", 36), head.writeUInt32LE(size, 40);
  return Buffer.concat([head, ...chunks.map((c) => Buffer.from(c.buffer, c.byteOffset, c.byteLength))]);
}

const loudness = (pcm) => Math.sqrt(pcm.reduce((n, s) => n + s * s, 0) / pcm.length) / 32768;

/** The first of these to answer; the next one is asked when it is late or fails. */
async function firstOf(makers, late) {
  return new Promise((ok, no) => {
    let left = makers.length;
    let started = 0;
    const next = () => {
      const make = makers[started++];
      if (!make) return;
      const timer = setTimeout(next, late);
      make().then(ok, (why) => {
        clearTimeout(timer);
        if (!--left) no(why);
        else next();
      });
    };
    next();
  });
}

/** "two ten pounds" is a sum of money, not two numbers. */
const tidy = (t) => t.replace(/\b([1-9]) (\d0|[1-9]\d)(?= (?:pounds?|dollars?|euros?|quid|bucks|francs?|people|percent|grams?|kilometres|miles)\b)/gi, "$1$2");

export class CloudEar {
  kept = []; // from before anybody spoke
  said = []; // since then
  spoken = 0; // ms of it that were loud
  quiet = 0; // ms since the last loud moment
  covers = 0; // frames the last words were made of
  text = "";
  floor = 0.004;
  #asks = new Set();

  /** heard(text, final, settled), failed(why). after: the ear before this one,
   * what it had not written down yet belongs to the next sentence. */
  constructor(key, { heard, failed, after, names = [], models = SPEECH.openrouter.hears, fetch = globalThis.fetch }) {
    Object.assign(this, { key, heard, failed, names, models, fetch });
    if (!after) return;
    this.floor = after.floor;
    const rest = after.last > (after.shown ?? 0) ? after.said.slice(Math.max(0, (after.shown ?? 0) - 2)) : [];
    if (rest.length < 5) return void (this.kept = after.said.slice(-BEFORE_MS / FRAME_MS));
    Object.assign(this, { said: rest, last: rest.length, spoken: 160 });
  }

  hear(bytes) {
    if (this.over) return;
    const pcm = slower(new Int16Array(bytes.buffer ?? bytes, bytes.byteOffset ?? 0, bytes.byteLength >> 1));
    const loud = loudness(pcm);
    this.floor = loud < this.floor ? this.floor + (loud - this.floor) * 0.2 : Math.min(this.floor * (this.said.length ? 1.003 : 1.01), 0.05); // a long sentence is no noise
    // While Paraglide speaks, what the echo canceller leaves of it is not the user.
    const speech = loud > Math.max(this.guard ? 0.02 : 0.006, this.floor * 2.8);
    if (speech) this.spoken += FRAME_MS, (this.quiet = 0), (this.last = this.said.length + this.kept.length);
    else this.quiet += FRAME_MS;
    if (!this.said.length) {
      this.kept.push(pcm);
      if (this.kept.length > BEFORE_MS / FRAME_MS) this.kept.shift();
      if (this.spoken < 80) return void (this.quiet > 400 && (this.spoken = 0));
      this.said = this.kept;
      this.last = this.said.length;
      this.kept = [];
      return;
    }
    this.said.push(pcm);
    if (this.said.length * FRAME_MS > LONGEST_S * 1000) this.said.splice(0, 50), (this.last -= 50), (this.covers -= 50);
    const fresh = this.last > this.covers;
    // At a breath at once; in the middle of a sentence now and then.
    // Half a word is only a guess.
    if (fresh && this.spoken >= (this.quiet ? 160 : GUESS_MS) && (this.quiet === QUIET_MS || (!this.#asks.size && (this.quiet >= QUIET_MS || this.said.length - this.covers >= EVERY_MS / FRAME_MS)))) this.#write();
  }

  async #write() {
    const mine = { covers: (this.covers = this.said.length) };
    this.#asks.add(mine);
    const data = wav(this.said).toString("base64");
    try {
      const text = await firstOf(this.models.map((model) => () => this.#ask(model, data)), LATE_MS);
      if (this.over || mine.covers < (this.shown ?? 0)) return;
      this.shown = mine.covers;
      this.text = text;
      if (this.finishing) return void (this.last <= mine.covers && this.#end());
      if (text) this.heard(text, false, this.last <= mine.covers);
      else if (this.quiet > 1200) Object.assign(this, { said: [], spoken: 0, covers: 0, shown: 0 }); // a door, a cough
    } catch (why) {
      if (this.over) return;
      if (this.finishing || (this.wrong = (this.wrong ?? 0) + 1) > 2) this.drop(), this.failed(why.message);
    } finally {
      this.#asks.delete(mine);
    }
  }

  async #ask(model, data) {
    const r = await this.fetch(`${API}/transcriptions`, {
      method: "POST",
      headers: { authorization: `Bearer ${this.key}`, "content-type": "application/json" },
      body: JSON.stringify({ model, input_audio: { data, format: "wav" }, ...(this.names.length ? { keyterms: this.names.slice(0, NAMES) } : {}) }),
      signal: AbortSignal.timeout(8000),
    });
    if (!r.ok) throw new Error(`speech-to-text answered ${r.status}`);
    return tidy(String((await r.json()).text ?? "").trim());
  }

  #end() {
    if (this.over) return;
    this.over = true;
    this.heard(this.text, true, true);
  }

  /** That was all: the final words follow. */
  finish() {
    if (this.over) return;
    this.finishing = true;
    if (!this.said.length || (this.last <= (this.shown ?? 0) && !this.#asks.size)) return this.#end();
    if (this.last > this.covers) this.#write();
  }

  drop() {
    this.over = true;
  }
}

/** Says sentences one after the other. `play(pcm)` gets 24 kHz pieces as they come. */
export class Voice {
  #kept = new Map();
  constructor(key, voice, { rate = 1, model = SPEECH.openrouter.speaks, fetch = globalThis.fetch } = {}) {
    Object.assign(this, { key, voice, rate: Math.min(1.2, Math.max(0.7, rate)), model, fetch }); // it takes no other
  }
  /** Seconds of sound it made. Throws when it could not speak. */
  async say(text, play, signal) {
    const known = this.#kept.get(text);
    if (known) return play(known), known.length / 2 / IN;
    const stop = AbortSignal.any([signal ?? new AbortController().signal, AbortSignal.timeout(30_000)]);
    const r = await this.fetch(`${API}/speech`, {
      method: "POST",
      headers: { authorization: `Bearer ${this.key}`, "content-type": "application/json" },
      body: JSON.stringify({ model: this.model, input: text, voice: this.voice, speed: this.rate, response_format: "pcm" }),
      signal: stop,
    });
    if (!r.ok) throw new Error(`the voice answered ${r.status}`);
    let odd = Buffer.alloc(0);
    const all = [];
    for await (const piece of r.body) {
      const b = Buffer.concat([odd, piece]);
      const even = b.length & ~1;
      odd = b.subarray(even);
      if (even) all.push(b.subarray(0, even)), play(b.subarray(0, even));
    }
    const pcm = Buffer.concat(all);
    if (!pcm.length) throw new Error("the voice said nothing");
    if (text.length < 60) {
      this.#kept.set(text, pcm);
      if (this.#kept.size > 40) this.#kept.delete(this.#kept.keys().next().value);
    }
    return pcm.length / 2 / IN;
  }
}
