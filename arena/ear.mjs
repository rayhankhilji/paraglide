// The ears and the voice of the desktop app, on real sound and in real time,
// without a window: desktop/main/speech.js and desktop/ui/turns.js as they are.
//
// In, a line of JSON each: {"user": "a.pcm", "after": 0.3}, {"say": "text"},
// {"state": {"working": true, "confirm": false}}, {"room": "noise.pcm"}.
// Out: {"draft"}, {"ask"}, {"order"}, {"hush"}, {"first": s after they stopped}, ...
import { readFileSync } from "node:fs";
import { createInterface } from "node:readline";
import { CloudEar, Voice, SPEECH } from "../desktop/main/speech.js";
import { Turn, meaning, own as notMine } from "../desktop/ui/turns.js";

const FRAME = 960;
const key = process.env.OPENROUTER_API_KEY;
const out = (o) => process.stdout.write(`${JSON.stringify({ t: now(), ...o })}\n`);
const t0 = performance.now();
const now = () => Math.round(performance.now() - t0) / 1000;
const voice = new Voice(key, process.env.VOICE ?? "sarah");
const LEAK = Number(process.env.LEAK ?? 0.03); // what echo cancelling leaves of its own voice

const pcm = (path) => {
  const b = readFileSync(path);
  return new Int16Array(b.buffer.slice(b.byteOffset, b.byteOffset + (b.length & ~1)));
};

let room = null;
let roomAt = 0;
let user = []; // sounds the user still makes: { pcm, at }
let own = []; // Paraglide's voice, waiting to be played
let speaking = false;
let spoken = "";
let saying = Promise.resolve();
let cut = new AbortController();
let ear;
let names = [];
let held; // a sentence that waits until the user has finished theirs
let turn;
const state = { working: false, confirm: false };

function attend() {
  held?.(true);
  held = null;
  const mine = (turn = new Turn(true));
  const after = ear;
  ear?.drop();
  const e = (ear = new CloudEar(key, {
    after,
    names,
    heard: (text, final, settled) => mine === turn && onHeard(text, final, settled),
    failed: (why) => (out({ deaf: why }), e === ear && attend()),
  }));
}

function onHeard(text, final, settled) {
  if (spoken) text = notMine(text, spoken);
  if (!text) return;
  out({ heard: text, settled });
  if (speaking) {
    const m = meaning(text, spoken, true, false, settled);
    if (!m) return;
    hush();
    turn.theirs = true;
  }
  turn.words(text, performance.now(), { settled });
  if (state.working) out({ draft: text });
  if (meaning(text) === "stop" && (state.working || state.confirm)) over();
}

function over() {
  const { text } = turn;
  const m = meaning(text, turn.theirs ? "" : spoken, false, !state.working && !state.confirm && !speaking);
  held?.(!m); // false: it answers what they had said before this
  held = null;
  attend();
  if (!m) return;
  if (m === "words" || ((m === "yes" || m === "no") && !state.confirm)) hush(), out({ ask: text });
  else out({ order: m, text });
}

function hush() {
  if (!speaking) return;
  cut.abort();
  cut = new AbortController();
  own = [];
  speaking = false;
  out({ hush: true });
}

function say(text) {
  const mine = cut;
  saying = saying.then(async () => {
    if (mine.signal.aborted) return;
    if (turn.speaking && !(await new Promise((ok) => (held = ok)))) return out({ dropped: text });
    const asked = performance.now();
    let first = true;
    spoken = `${spoken} ${text}`.slice(-600);
    speaking = true;
    try {
      await voice.say(text, (b) => {
        if (mine.signal.aborted) return;
        if (first) (first = false), out({ voice: Math.round(performance.now() - asked) / 1000, text });
        own.push(new Int16Array(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)));
      }, mine.signal);
    } catch (why) {
      if (!mine.signal.aborted) out({ mute: why.message });
    }
    while (own.length && !mine.signal.aborted) await new Promise((ok) => setTimeout(ok, 20));
    if (mine.signal.aborted) return;
    speaking = false;
    // What it heard was itself; or already the user, whose first word must not be lost.
    if (ear.spoken && !turn.speaking && !meaning(turn.text, spoken)) attend();
    out({ spoken: text });
    setTimeout(() => speaking || (spoken = ""), 1200);
  });
}

function take(list, n) {
  // The next n samples of what is queued.
  const got = new Float32Array(n);
  let i = 0;
  while (i < n && list.length) {
    const head = list[0];
    const some = Math.min(n - i, head.length);
    for (let k = 0; k < some; k++) got[i + k] = head[k];
    i += some;
    if (some === head.length) list.shift();
    else list[0] = head.subarray(some);
  }
  return [got, i];
}

let next = performance.now();
let talking = false;
function tick() {
  while (performance.now() >= next) {
    next += 40;
    const [mine] = take(own, FRAME);
    const mix = new Int16Array(FRAME);
    let any = false;
    const u = user[0];
    let peak = 0;
    for (let i = 0; i < FRAME; i++) {
      let s = mine[i] * LEAK;
      if (room) s += room[roomAt++ % room.length];
      if (u && u.at < u.pcm.length) (s += u.pcm[u.at++]), (any = true);
      mix[i] = Math.max(-32767, Math.min(32767, s));
      peak = Math.max(peak, Math.abs(mix[i]) / 32768);
    }
    if (any && !talking) (talking = true), out({ begins: u.name });
    if (u && u.at >= u.pcm.length) user.shift(), (talking = false), out({ ends: u.name });
    const buf = Buffer.from(mix.buffer);
    ear.hear(buf);
    const what = turn.hear(peak, performance.now(), speaking);
    if (state.working && !speaking && turn.goesOn(performance.now())) out({ draft: "" });
    if (what === "over") over();
    else if (what === "fresh") attend();
    else if (what === "draft" && !state.working && !state.confirm && !speaking && meaning(turn.text, spoken, false, true) === "words") out({ draft: turn.text });
  }
  ear.guard = speaking;
  setTimeout(tick, 8);
}

/** Without the silence a voice engine leaves at both ends: "ends" is when they stop. */
function trimmed(p) {
  let [a, b] = [0, p.length];
  while (a < b && Math.abs(p[a]) < 500) a++;
  while (b > a && Math.abs(p[b - 1]) < 500) b--;
  return p.subarray(Math.max(0, a - 1200), b);
}

attend();
tick();
createInterface({ input: process.stdin }).on("line", (line) => {
  const m = JSON.parse(line);
  if (m.room) room = pcm(m.room);
  if (m.user) setTimeout(() => user.push({ pcm: trimmed(pcm(m.user)), at: 0, name: m.name }), (m.after ?? 0) * 1000);
  if (m.names) (names = m.names), (ear.names = names);
  if (m.say) say(m.say);
  if (m.state) Object.assign(state, m.state);
  if (m.hush) hush();
}).on("close", () => process.exit(0));
out({ ready: true });
