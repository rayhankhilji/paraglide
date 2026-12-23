// What Paraglide does by itself at set times. The brain writes the list
// (src/paraglide/direct/regular.py); this is the clock that starts each one.
import { readFileSync, writeFileSync } from "node:fs";

const DAYS = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"];
export const LATE_MS = 30 * 60_000; // the computer slept, or they were busy: still worth it
const TICK_MS = 15_000;

const read = (file, or) => {
  try {
    return JSON.parse(readFileSync(file, "utf8"));
  } catch {
    return or;
  }
};
const pad = (n) => String(n).padStart(2, "0");
const dayOf = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

/** Those whose time has come and that did not run today. done: { id: day }. */
export function due(rows, done, now) {
  const today = dayOf(now);
  return rows.filter(({ id, at, days, day, since }) => {
    const [h, m] = String(at).split(":").map(Number);
    const time = new Date(now.getFullYear(), now.getMonth(), now.getDate(), h, m);
    const late = now - time;
    if (!(late >= 0 && late < LATE_MS) || done[id] === `${today} ${at}`) return false;
    if (since && new Date(since) > time) return false; // asked for at nine: "every day at eight" begins tomorrow
    return day ? day === today : Boolean(days?.includes(DAYS[now.getDay()]));
  });
}

export class Regular {
  /** start(row): false when it cannot run now; it is tried again. */
  constructor(file, start, now = () => new Date()) {
    Object.assign(this, { file, start, now });
    this.doneFile = `${file}.done`;
    this.done = read(this.doneFile, {});
  }
  run() {
    this.timer = setInterval(() => this.tick(), TICK_MS);
  }
  tick() {
    const now = this.now();
    const rows = read(this.file, []);
    if (!Array.isArray(rows)) return;
    const [next] = due(rows, this.done, now); // one at a time: the next one waits its turn
    if (!next || this.start(next) === false) return;
    const ids = new Set(rows.map((r) => r.id));
    this.done = { ...Object.fromEntries(Object.entries(this.done).filter(([id]) => ids.has(id))), [next.id]: `${dayOf(now)} ${next.at}` };
    try {
      writeFileSync(this.doneFile, JSON.stringify(this.done));
    } catch {} // then only this run of the app knows
  }
}
