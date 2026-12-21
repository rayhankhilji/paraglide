// The welcome film: a request becomes the globe, the globe opens the apps,
// one cursor does the work, and it all folds back into a finished request.
// Everything is a function of `t`, so any moment can be drawn on its own.
import { flight } from "./flight.js";
import { clamp, mix, settle, smooth } from "./motion.js";

export const LENGTH = 13_200;
const ASKED = "Plan a tree-planting day for Saturday";
const OPEN = 2500; // the request folds into the globe
const CLOSE = 10_300; // and unfolds again
const PILL = { w: 420, h: 60 };
const GLOBE = 148;
const APP = { w: 208, h: 138 };

const lights = "<i></i><i></i><i></i>";
const APPS = {
  mail: `<header>${lights}<b>Mail</b></header><div class="mail"><p>To <em>24 friends</em></p><p>Saturday is tree day</p><span></span><span></span><span class="short"></span><u>Send</u></div>`,
  calendar: `<header>${lights}<b>Calendar</b></header><div class="calendar"><s>Thu</s><s>Fri</s><s>Sat</s><i style="--c:#cfe6ff;grid-area:2/1/4/2"></i><i style="--c:#ffe3b3;grid-area:3/2/4/3"></i><i class="new" style="--c:#4ecc54;grid-area:2/3/5/4">Tree day<br>9:00</i></div>`,
  sheet: `<header>${lights}<b>Budget</b></header><div class="sheet"><b>Item</b><b>Qty</b><b>Cost</b><a>Saplings</a><a class="v">40</a><a class="v">$120</a><a>Shovels</a><a class="v">12</a><a class="v">$96</a><a>Lunch</a><a class="v">24</a><a class="v">$168</a></div>`,
  map: `<header>${lights}<b>Maps</b></header><div class="map"><svg viewBox="0 0 208 110"><path class="park" d="M118 0h90v74q-46 14-78-8t-12-66Z"/><path class="water" d="M0 78q44-20 84 4t124 6v22H0Z"/><path class="road" d="M-6 30 214 62M58-6 84 116M164-6 136 116"/><path class="route" pathLength="1" d="M66 36 128 45 150 48 158 24"/><circle class="start" cx="66" cy="36" r="5"/><path class="pin" d="M158 24c-9-9-10-20 0-20s9 11 0 20Z"/></svg></div>`,
  notes: `<header>${lights}<b>Notes</b></header><div class="notes"><h4>Saturday</h4><p><i></i>Pick the park</p><p><i></i>Order 40 saplings</p><p><i></i>Invite everyone</p></div>`,
  photos: `<header>${lights}<b>Poster</b></header><div class="poster"><img src="assets/globe.webp" alt=""><b>Tree day</b><small>Sat 9:00 · Riverside Park</small></div>`,
};
const ORDER = ["map", "calendar", "sheet", "photos", "mail", "notes"];

// When the cursor sets off, for which app, where on it, and what it does.
const WORK = [
  [3500, "notes", -78, 0], [4180, "map", 54, -28], [5000, "notes", -78, 23], [5560, "sheet", 20, -8], [6000, "sheet", 74, 16],
  [6480, "sheet", 20, 40], [7000, "calendar", 66, 6], [7800, "photos", 0, 30], [8560, "mail", 68, 48], [9400, "notes", -78, 46],
].map(([start, app, x, y], i) => ({ start, app, x, y, i }));

const word = (i) => 760 + i * 230;

export class Film {
  constructor(root) {
    root.innerHTML = `
      ${ORDER.map((id) => `<div class="app" data-id="${id}">${APPS[id]}</div>`).join("")}
      <div class="orb"><img src="assets/globe.webp" alt=""></div>
      <div class="pill"><p class="asked">${ASKED.split(" ").map((w) => `<span>${w} </span>`).join("")}</p><p class="done">All set for Saturday</p>
        <div class="bars"><i></i><i></i><i></i><i></i></div><svg class="tick" viewBox="0 0 24 24"><path pathLength="1" d="m6 12.5 4 4 8-9"/></svg></div>
      <div class="hand"><img src="assets/cursor.svg" alt=""></div>`;
    const one = (q) => root.querySelector(q);
    Object.assign(this, { pill: one(".pill"), orb: one(".orb"), hand: one(".hand"), asked: one(".asked"), doneText: one(".done"), bars: one(".bars"), tick: one(".tick path") });
    this.words = [...root.querySelectorAll(".asked span")];
    this.apps = Object.fromEntries(ORDER.map((id) => [id, one(`[data-id=${id}]`)]));
    this.on = (id, q) => [...this.apps[id].querySelectorAll(q)];
    this.parts = {
      ticks: this.on("notes", "i").slice(3), cells: this.on("sheet", ".v"), event: this.on("calendar", ".new")[0], route: this.on("map", ".route")[0],
      pin: this.on("map", ".pin")[0], send: this.on("mail", "u")[0], poster: this.on("photos", ".poster")[0],
    };
  }

  /** Where an app is: centre, scale, tilt, and how much it has the stage. */
  #place(id, t) {
    const i = ORDER.indexOf(id);
    const out = settle(OPEN + 180 + i * 45, OPEN + 1350 + i * 45, t) * (1 - smooth(CLOSE - 420 + i * 25, CLOSE + 60 + i * 25, t));
    const a = ((i * 60 - 90 + 30 * ((t - OPEN) / (CLOSE - OPEN))) * Math.PI) / 180;
    const bob = Math.sin(t / 900 + i * 2) * 3;
    const focus = WORK.reduce((most, w, k) => {
      if (w.app !== id) return most;
      let last = k;
      while (WORK[last + 1]?.app === id) last++;
      const end = WORK[last + 1]?.start ?? CLOSE - 500;
      return Math.max(most, smooth(w.start - 40, w.start + 300, t) * (1 - smooth(end, end + 380, t)));
    }, 0);
    const near = Math.sin(a);
    return {
      x: Math.cos(a) * 292 * out * (1 - 0.1 * focus), y: (near * 116 + bob) * out * (1 - 0.12 * focus),
      scale: mix(0.2, mix(0.74 + near * 0.05, 1.06, focus), out), turn: Math.cos(a) * 7 * (1 - focus), yaw: -Math.cos(a) * 24 * (1 - focus),
      out, focus, z: Math.round(100 + (focus > 0.02 ? 100 + focus * 50 : near * 40)),
    };
  }

  draw(t) {
    // The request, the globe, and the way between them.
    const fold = smooth(OPEN, OPEN + 520, t) * (1 - smooth(CLOSE, CLOSE + 520, t));
    const words = 1 - smooth(OPEN - 40, OPEN + 200, t);
    const finished = smooth(CLOSE + 280, CLOSE + 560, t);
    const leaving = smooth(LENGTH - 300, LENGTH, t);
    const breath = 1 + 0.012 * Math.sin(t / 420);
    const width = mix(PILL.w, GLOBE, fold ** 1.4);
    const height = mix(PILL.h, GLOBE, fold);
    const { pill, orb, hand, parts } = this;
    pill.style.width = `${width}px`;
    pill.style.height = `${height}px`;
    pill.style.opacity = 1 - smooth(0.55, 0.95, fold);
    pill.style.transform = `translate(-50%, -50%) scale(${1 + 0.03 * Math.sin(Math.PI * fold)})`;
    orb.style.opacity = smooth(0.3, 0.8, fold);
    const pop = 1 + 0.07 * Math.sin(Math.PI * smooth(OPEN + 420, OPEN + 900, t));
    orb.style.transform = `translate(-50%, -50%) scale(${mix(0.45, 1, fold) * pop * breath})`;
    orb.style.filter = fold < 1 ? `blur(${(1 - fold) * 9}px)` : "none";

    this.words.forEach((el, i) => {
      const k = smooth(word(i), word(i) + 260, t);
      el.style.opacity = k;
      el.style.filter = k < 1 ? `blur(${(1 - k) * 6}px)` : "none";
    });
    this.asked.style.opacity = t < CLOSE ? words : 0;
    this.asked.style.filter = words < 1 ? `blur(${(1 - words) * 8}px)` : "none";
    this.doneText.style.opacity = finished * (1 - leaving);
    this.doneText.style.filter = finished < 1 ? `blur(${(1 - finished) * 8}px)` : "none";
    this.tick.style.strokeDashoffset = 1 - smooth(CLOSE + 480, CLOSE + 820, t);
    this.tick.parentElement.style.opacity = t > CLOSE ? 1 - leaving : 0;
    const talking = smooth(420, 760, t) * words * (t < CLOSE ? 1 : 0);
    this.bars.style.opacity = talking;
    [...this.bars.children].forEach((b, i) => {
      const voice = Math.abs(Math.sin(t / (97 + i * 21) + i * 2.1) * Math.sin(t / 310 + i));
      b.style.height = `${5 + 24 * voice * talking * (1 - smooth(OPEN - 260, OPEN, t)) * (i % 3 ? 1 : 0.65)}px`;
    });

    // The apps round it.
    const at = {};
    for (const id of ORDER) {
      const p = (at[id] = this.#place(id, t));
      const el = this.apps[id];
      el.style.opacity = smooth(0.02, 0.35, p.out);
      el.style.zIndex = p.z;
      el.style.transform = `translate(-50%, -50%) translate(${p.x}px, ${p.y}px) perspective(700px) rotateY(${p.yaw}deg) rotateZ(${p.turn}deg) scale(${p.scale})`;
    }

    // The cursor leaves the globe, works, and goes home.
    const spot = (w) => (w ? { x: at[w.app].x + w.x * at[w.app].scale, y: at[w.app].y + w.y * at[w.app].scale } : { x: 0, y: 4 });
    const n = WORK.findLastIndex((w) => t >= w.start);
    const home = t > CLOSE - 560;
    const from = spot(home ? WORK.at(-1) : WORK[n - 1]);
    const way = flight(from, home ? { x: 0, y: 4 } : spot(WORK[Math.max(n, 0)]));
    const p = way.at(t - (home ? CLOSE - 560 : (WORK[n]?.start ?? Infinity)));
    const landedAt = (w) => w.start + 420;
    const press = WORK.reduce((k, w) => k + Math.max(0, 1 - Math.abs(t - landedAt(w) - 50) / 80), 0);
    hand.style.opacity = smooth(WORK[0].start - 120, WORK[0].start + 60, t) * (1 - smooth(CLOSE - 200, CLOSE, t));
    hand.style.transform = `translate(${p.x - 3}px, ${p.y - 3}px) scale(${1 - 0.16 * press}) rotate(${p.way}rad) scale(${1 + p.speed * 0.3}, ${1 - p.speed * 0.15}) rotate(${-p.way}rad)`;

    // What each click did.
    const did = (i, over = 260) => smooth(landedAt(WORK[i]), landedAt(WORK[i]) + over, t) * (t < CLOSE + 100 ? 1 : 0);
    parts.ticks.forEach((el, i) => el.style.setProperty("--k", did([0, 2, 9][i])));
    parts.cells.forEach((el, i) => (el.style.opacity = did(3 + Math.floor(i / 2), 200)));
    parts.route.style.strokeDashoffset = 1 - did(1, 620);
    parts.pin.style.scale = did(1, 300) + 0.25 * Math.sin(Math.PI * did(1, 420));
    parts.event.style.scale = `1 ${did(6, 320)}`;
    parts.poster.style.setProperty("--k", did(7, 420));
    parts.send.style.setProperty("--k", did(8, 300));
    parts.send.textContent = did(8) > 0.5 ? "Sent" : "Send";
  }
}
