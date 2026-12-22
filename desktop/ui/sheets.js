// The panels Paraglide draws while it talks: they rise out of its three dots,
// fill up as the model writes, answer to the hand at once, and can be moved,
// or thrown off the screen.
import { el, isWide, make } from "./parts.js";
import { reduced } from "./motion.js";

const home = document.getElementById("sheets");
const GAP = 16;
let foot = 84; // room for the bar below
const FLICK = 1.1; // px per ms
const SLIDE_MS = 160;
const TELL_MS = 250;
const open = new Map(); // id -> Sheet, the newest last
document.body.className = eco.platform;

class Sheet {
  constructor(id) {
    this.id = id;
    this.values = {};
    this.parts = new Map();
    this.follows = new Map();
    this.waits = new Map(); // "part/n" -> what to do when it did not work
    this.title = el("h1");
    this.body = el("div", "parts");
    const close = el("button", "close");
    close.type = "button";
    close.setAttribute("aria-label", "Close");
    close.innerHTML = `<svg viewBox="0 0 24 24"><path d="m7 7 10 10M17 7 7 17"/></svg>`;
    close.addEventListener("click", () => this.close());
    this.head = el("header", "", el("span", "dots", el("i"), el("i"), el("i")), this.title, close);
    this.element = el("article", "sheet", this.head, this.body);
    this.element.setAttribute("role", "dialog");
    this.element.tabIndex = -1;
    this.drags();
    this.element.addEventListener("pointerdown", (e) => {
      if (e.target.closest("textarea")) eco.send("type");
    });
    this.body.addEventListener("scroll", () => this.fade());
    this.body.addEventListener("animationend", () => this.fade());
    home.append(this.element);
    sizes.observe(this.element);
  }

  start(title) {
    this.title.textContent = title;
    this.element.setAttribute("aria-label", title);
    this.old = new Set(this.parts.keys()); // they stay until something takes their place
    this.busy(true);
  }
  busy(yes) {
    this.element.classList.toggle("busy", yes);
    this.element.classList.toggle("empty", yes && !this.parts.size);
  }

  part(p) {
    const e = make(p, this.scope(p.id));
    e.hidden = p.kind === "text" && p.text.trim().toLowerCase() === this.title.textContent.trim().toLowerCase(); // it is written above already
    // A panel started again: its new parts take the old ones' places in turn.
    const was = this.parts.get(p.id) ?? (this.old?.size ? this.parts.get([...this.old][0]) : null);
    const before = was?.dataset.id;
    if (was) {
      was.replaceWith(e);
      this.parts.delete(before);
      this.old?.delete(before);
      if (before !== p.id) this.forget(before);
      e.classList.add("changed");
    } else if (this.parts.has(p.after)) this.parts.get(p.after).after(e);
    else this.body.append(e);
    this.old?.delete(p.id);
    this.parts.set(p.id, e);
    if (isWide(p)) this.element.classList.add("wide");
    this.element.classList.remove("empty");
    this.again();
    requestAnimationFrame(() => this.fade());
  }
  gone(id) {
    const e = this.parts.get(id);
    if (!e) return;
    this.parts.delete(id);
    this.forget(id);
    e.classList.add("leaving");
    e.addEventListener("animationend", () => e.remove(), { once: true });
    if (reduced.matches) e.remove();
  }
  /** The model is done: what it did not write again is gone. */
  settle() {
    for (const id of this.old ?? []) this.gone(id);
    this.old = null;
    this.busy(false);
    if (!this.parts.size) this.close();
  }

  /** What a part may do. Its formulas are forgotten with it. */
  scope(id) {
    this.follows.set(id, []);
    const sheet = this;
    return {
      get values() { return sheet.values; },
      follow: (f) => sheet.follows.get(id).push(f),
      set: (name, value) => sheet.set(name, value),
      press: (...a) => sheet.press(...a),
      slide: (part) => sheet.slide(part),
    };
  }
  forget(id) {
    this.follows.delete(id);
  }
  again() {
    for (const f of [...this.follows.values()].flat()) {
      try {
        f();
      } catch {
        // A formula that can't be worked out leaves its part as it was.
      }
    }
  }

  set(name, value) {
    this.values[name] = value;
    for (const b of this.element.querySelectorAll(".worked")) b.classList.remove("worked"), (b.disabled = false);
    this.again();
    clearTimeout(this.telling);
    this.telling = setTimeout(() => this.send("values"), TELL_MS);
  }
  send(kind, more = {}) {
    clearTimeout(this.telling);
    eco.send("sheet", { id: this.id, kind, values: kind === "closed" ? {} : { ...this.values }, ...more });
  }
  /** `direct`: it runs without the model, and says so when it has. */
  press(part, n, direct, failed) {
    const b = this.element.querySelector(`[data-press="${part}/${n}"]`);
    b?.classList.add("sent");
    if (failed) this.waits.set(`${part}/${n}`, failed);
    this.send("press", { part, n, direct });
  }
  slide(part) {
    if (this.sliding) return void (this.slid = true);
    this.press(part, 0, true);
    this.sliding = setTimeout(() => {
      this.sliding = null;
      if (this.slid) this.slid = false, this.slide(part);
    }, SLIDE_MS);
  }
  pressed(part, n, ok) {
    const b = this.element.querySelector(`[data-press="${part}/${n}"]`);
    b?.classList.remove("sent");
    if (!ok) this.waits.get(`${part}/${n}`)?.();
    this.waits.delete(`${part}/${n}`);
    if (!b || (ok && b.classList.contains("key"))) return;
    b.classList.add(ok ? "worked" : "failed");
    if (ok) b.disabled = true; // sent once is enough, until something on the panel changes
    else setTimeout(() => b.classList.remove("failed"), 1400);
  }

  fade() {
    const { scrollHeight, scrollTop, clientHeight } = this.body;
    this.body.classList.toggle("more", scrollHeight - scrollTop - clientHeight > 8);
  }

  close(told = true, away = [0, 40]) {
    if (!open.delete(this.id)) return;
    if (told) this.send("closed");
    const [x, y] = away;
    const { element } = this;
    sizes.unobserve(element);
    const from = element.style.translate || "0 0";
    const [a, b] = from.split(" ").map(parseFloat);
    element.animate([{}, { opacity: 0, translate: `${a + x}px ${(b || 0) + y}px`, scale: 0.94 }], { duration: reduced.matches ? 1 : 200, easing: "cubic-bezier(.3,0,.8,.4)", fill: "forwards" }).finished.then(() => element.remove());
    arrange();
  }

  drags() {
    let from = null;
    this.head.addEventListener("pointerdown", (e) => {
      if (e.target.closest("button") || e.button) return;
      const at = this.element.getBoundingClientRect();
      from = { x: e.clientX, y: e.clientY, left: at.left, bottom: innerHeight - at.bottom, track: [[e.timeStamp, e.clientX, e.clientY]] };
      this.head.setPointerCapture(e.pointerId);
      this.element.classList.add("held");
      raise(this);
    });
    this.head.addEventListener("pointermove", (e) => {
      if (!from) return;
      this.free = { x: from.left + e.clientX - from.x, y: from.bottom - (e.clientY - from.y) };
      from.track = [...from.track, [e.timeStamp, e.clientX, e.clientY]].filter(([t]) => e.timeStamp - t < 90);
      place(this);
    });
    const up = (e) => {
      if (!from) return;
      const [t, x, y] = from.track[0];
      const ms = Math.max(8, e.timeStamp - t);
      const [vx, vy] = [(e.clientX - x) / ms, (e.clientY - y) / ms];
      from = null;
      this.element.classList.remove("held");
      if (Math.hypot(vx, vy) > FLICK) return this.close(true, [vx * 260, vy * 260]);
      if (this.free) arrange();
    };
    this.head.addEventListener("pointerup", up);
    this.head.addEventListener("pointercancel", up);
  }
}

// ---- where they are

const sizes = new ResizeObserver(() => {
  for (const s of open.values()) s.fade();
  room();
});

function raise(sheet) {
  open.delete(sheet.id);
  open.set(sheet.id, sheet);
  [...open.values()].forEach((s, i) => (s.element.style.zIndex = i));
}

function place(sheet) {
  const { x, y } = sheet.free;
  const { offsetWidth: w, offsetHeight: h } = sheet.element;
  sheet.element.style.translate = `${Math.round(Math.min(innerWidth - 60, Math.max(60 - w, x)))}px ${-Math.round(Math.min(innerHeight - 48, Math.max(48 - h, y)))}px`;
  room();
}

/** Side by side above the bar, the newest on the right; those there is no
 * room for fold up to their title. One the user has moved stays there. */
function arrange() {
  const row = [...open.values()].filter((s) => !s.free);
  let left = innerWidth - 2 * GAP;
  let full = 0;
  for (const s of [...row].reverse()) {
    const w = s.element.classList.contains("wide") ? 520 : 412;
    s.element.classList.toggle("folded", (full > 0 && left < w + GAP) || full > 2);
    if (!s.element.classList.contains("folded")) left -= w + GAP, full++;
  }
  const flat = row.filter((s) => !s.element.classList.contains("folded"));
  const total = flat.reduce((sum, s) => sum + s.element.offsetWidth + GAP, -GAP);
  let x = Math.round((innerWidth - total) / 2);
  for (const s of flat) {
    s.element.style.translate = `${x}px ${-foot}px`;
    x += s.element.offsetWidth + GAP;
  }
  let up = foot;
  for (const s of row.filter((f) => f.element.classList.contains("folded")).reverse()) {
    s.element.style.translate = `${GAP}px ${-up}px`;
    up += 52 + 8;
  }
  for (const s of open.values()) if (s.free) place(s);
  room();
}

/** Only there do clicks belong to the panels. */
let last = "";
function room() {
  const rects = [...open.values()].map((s) => {
    const { offsetWidth: width, offsetHeight: height, style } = s.element;
    const [x, y] = style.translate.split(" ").map(parseFloat);
    return { x, y: innerHeight - height + (y || 0), width, height };
  });
  if (last !== (last = JSON.stringify(rects))) eco.send("panels", rects);
}

addEventListener("resize", arrange);
home.addEventListener("click", (e) => {
  const folded = e.target.closest(".folded");
  const sheet = folded && [...open.values()].find((s) => s.element === folded);
  if (sheet && !e.target.closest(".close")) raise(sheet), arrange();
});
addEventListener("keydown", (e) => {
  if (e.key === "Escape") [...open.values()].at(-1)?.close();
  if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) e.target.closest(".sheet")?.querySelector(".do.main")?.click();
});

// ---- what the brain says

eco.on("sheet", ({ op, id, title, part, n, ok }) => {
  let sheet = open.get(id);
  if (op === "show") {
    if (!sheet) {
      sheet = new Sheet(id);
      open.set(id, sheet);
      sheet.start(title);
      arrange();
      sheet.element.classList.add("in");
    } else sheet.start(title), raise(sheet);
    return arrange();
  }
  if (!sheet) return;
  if (op === "part") return sheet.part(part), arrange();
  if (op === "gone") return sheet.gone(part.id);
  if (op === "hide") return sheet.close(false);
  if (op === "pressed") sheet.pressed(part.id, n, ok);
});
eco.on("foot", (height) => {
  foot = Math.max(84, height + 14);
  home.style.setProperty("--foot", `${foot}px`);
  arrange();
});
eco.on("settle", () => [...open.values()].forEach((s) => (s.old || s.element.classList.contains("busy")) && s.settle()));
eco.on("clear", (told) => [...open.values()].forEach((s) => s.close(told !== false)));
