// Whose turn it is to speak. No page and no clock of its own: it is told what
// the microphone hears and which words came of it, and says when the user has
// paused (the model can start) and when they are done.
import { isEcho, order, unfinished } from "./words.js";

const SPOKE = 0.035; // louder than a quiet room
const PAUSE_MS = 550; // this much silence ends a sentence
const ENDED_MS = 480; // or this, when it was written down as a whole one
const STUCK_MS = 2200; // sound goes on, and no words come of it
const NOISY_MS = 1000; // no new words for this long ends one too: music plays, a café talks
const MORE_MS = 1200; // or this, when it can't have been all
const DRAFT_MS = 280; // words that stand this long already go to the model
const WHOLE_MS = 320; // or this, when there is nothing left to say
const NOBODY_MS = 9000;
const VOICE_MS = [200, 4000]; // sound without a break this long is somebody speaking: shorter is a knock, longer a machine
const TELL_MS = 300;
const LISTENS = /^(?:m+-?h?m*|uh-?huh|ah+|oh+|hm+|wow|ok(?:ay)?|right|sure|good|great|cool|nice|thanks|you|so|and|the|i)\W*$/i; // said by who listens, or made of noise
const FRESH_MS = 45_000; // a recognizer that heard nothing for this long is replaced

/** What words mean that came in while hands-free: null, they are none of the
 * user's; an order to the bar (stop, leave, yes, no); or "words", for the model.
 * spoken: what Paraglide said just now. idle: it does nothing that could be
 * stopped, so "pause" is about the music. settled: the recognizer is sure of
 * it; one word over Paraglide's voice ("next") counts only then. */
export function meaning(text, spoken = "", speaking = false, idle = false, settled = false) {
  const t = text.trim();
  if (!t || (spoken && isEcho(t, spoken))) return null;
  if (idle && /^(?:\w+,? )?pause\b/i.test(t)) return "words";
  return order(t) ?? (speaking && t.split(/\s+/).length < 2 && !(settled && !LISTENS.test(t)) ? null : "words");
}

/** Without Paraglide's own last words, when the microphone still caught them. */
export function own(text, spoken) {
  const plain = (t) => t.toLowerCase().match(/[\p{L}\p{N}']+/gu) ?? [];
  const mine = plain(spoken);
  const words = text.split(/\s+/);
  for (let n = Math.min(words.length - 1, mine.length); n >= 3; n--) {
    const head = plain(words.slice(0, n).join(" "));
    const hits = head.filter((w) => mine.includes(w)).length;
    if (hits >= head.length * 0.85 && mine.includes(head.at(-1)) && /[.!?…,]$/.test(words[n - 1])) return words.slice(n).join(" ");
  }
  return text;
}

export class Turn {
  since = 0;
  loud = 0;
  said = 0;
  text = "";
  spoke = false;
  theirs = false; // these words stopped Paraglide: they are the user's, whatever it had just said
  /** open: hands-free, it listens on when nobody speaks. */
  constructor(open = false) {
    this.open = open;
  }
  run = 0; // ms of sound without a break
  told = 0;
  /** Now and then while somebody speaks, words or not: nothing is sent off meanwhile. */
  goesOn(now) {
    if (this.run < VOICE_MS[0] || this.run > VOICE_MS[1] || now - this.told < TELL_MS) return false;
    this.told = now;
    return true;
  }
  over = 0; // ms the user has been talking over Paraglide
  /** 40 ms of sound. `mute`: Paraglide itself is speaking.
   * draft: these words can go to the model already; over: the sentence is
   * done; nobody: there was none; fresh: time for a new recognizer. */
  hear(peak, now, mute = false) {
    this.since ||= now; // not before: macOS may first have asked for the microphone
    // A room that is never quiet: only what stands out from it is speech.
    this.floor = this.floor === undefined ? Math.min(peak, 0.02) : peak < this.floor ? this.floor + (peak - this.floor) * 0.3 : this.floor * 1.004;
    if (peak > Math.max(SPOKE, Math.min(0.2, this.floor * 3))) {
      this.loud = now;
      this.run = mute ? 0 : this.run + 40;
      if (!mute) this.spoke = true;
      this.over = mute ? this.over + 40 : 0;
      if (this.settled && (this.more = (this.more ?? 0) + 1) > 3) this.settled = false; // they go on
    } else if (now - this.loud > 240) this.over = this.run = 0;
    const { text } = this;
    const partial = unfinished(text);
    const pause = this.whole ? WHOLE_MS : partial ? MORE_MS : this.settled && /[.?!]$/.test(text) ? ENDED_MS : PAUSE_MS;
    const still = now - this.loud;
    const knows = this.settled !== undefined;
    const quiet = still > pause && (knows ? this.settled : now - this.said > pause * 0.8);
    if (this.spoke && (quiet || (text && now - this.said > (knows ? STUCK_MS : Math.max(NOISY_MS, pause * 1.4))))) return "over";
    if (text && !partial && text !== this.drafted && !this.whole && !order(text) && (this.settled ?? now - this.said > DRAFT_MS)) {
      this.drafted = text;
      return "draft";
    }
    if (text || now - this.since < (this.open ? FRESH_MS : NOBODY_MS)) return null;
    return this.open ? "fresh" : "nobody";
  }
  /** They are in the middle of it: nobody talks into that. */
  get speaking() {
    return this.spoke && Boolean(this.text || this.over > 200);
  }
  /** What was said so far. settled: nothing that was said is missing in it,
   * from a recognizer that knows; else the time that words stand tells. */
  words(text, now, { whole = false, settled } = {}) {
    this.more = 0;
    if (text !== this.text) Object.assign(this, { text, said: now, loud: settled ? this.loud : Math.max(this.loud, now - PAUSE_MS / 2) });
    Object.assign(this, { whole, settled, spoke: true });
  }
}
