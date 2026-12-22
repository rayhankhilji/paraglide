// What Paraglide draws over the screen while it explains: outlines, arrows,
// numbered steps, notes and handwriting. Each one draws itself in, stays long
// enough to read, and goes.
const SVG = "http://www.w3.org/2000/svg";
const STAYS_MS = 7000;
const READ_MS = 55; // more for each letter
const GONE_MS = 260;
const EDGE = 12;
const NAMED = { red: "#ff5a52", orange: "#ff8a1f", yellow: "#ffc21a", green: "#4ecc54", mint: "#39d3b0", teal: "#2bb8c4", cyan: "#32b9f5", blue: "#1e88fd", indigo: "#6a6cff", purple: "#a565f5", pink: "#ff5fa2", brown: "#a87a4d", gray: "#9aa0a6", white: "#ffffff", black: "#171717" };
const INK = { pen: { width: 4, speed: 700 }, marker: { width: 18, speed: 900 }, stroke: { width: 4, speed: 1400 } };

const color = (c) => NAMED[c] ?? (/^#[0-9a-f]{6}([0-9a-f]{2})?$/.test(c ?? "") ? c : NAMED.blue);
/** Black or white, whichever can be read on this colour. */
function on(hex) {
  const [r, g, b] = [1, 3, 5].map((i) => (parseInt(hex.slice(i, i + 2), 16) / 255) ** 2.2);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.36 ? "#171717" : "#fff";
}
const f = (n) => n.toFixed(1);

/** A line through the points with no corners. */
export function smoothPath(p) {
  if (p.length < 3) return `M${p.map(({ x, y }) => `${f(x)} ${f(y)}`).join("L")}`;
  let d = `M${f(p[0].x)} ${f(p[0].y)}`;
  for (let i = 0; i < p.length - 1; i++) {
    const [a, b, c, e] = [p[i - 1] ?? p[i], p[i], p[i + 1], p[i + 2] ?? p[i + 1]];
    d += `C${f(b.x + (c.x - a.x) / 6)} ${f(b.y + (c.y - a.y) / 6)} ${f(c.x - (e.x - b.x) / 6)} ${f(c.y - (e.y - b.y) / 6)} ${f(c.x)} ${f(c.y)}`;
  }
  return d;
}

function arrow([a, b], straight) {
  const long = Math.hypot(b.x - a.x, b.y - a.y) || 1;
  const bow = straight ? 0 : Math.min(46, long * 0.2);
  const m = { x: (a.x + b.x) / 2 - ((b.y - a.y) / long) * bow, y: (a.y + b.y) / 2 + ((b.x - a.x) / long) * bow };
  const way = Math.atan2(b.y - m.y, b.x - m.x);
  const head = Math.min(18, 8 + long * 0.08);
  const wing = (turn) => `${f(b.x - head * Math.cos(way + turn))} ${f(b.y - head * Math.sin(way + turn))}`;
  return [`M${f(a.x)} ${f(a.y)}Q${f(m.x)} ${f(m.y)} ${f(b.x)} ${f(b.y)}`, `M${wing(0.55)}L${f(b.x)} ${f(b.y)}L${wing(-0.55)}`];
}

export class Ink {
  #all = new Set();

  /** lines: an <svg>, notes: a <div>, both over the whole screen. `changed(n)`: how many are left. */
  constructor(lines, notes, changed) {
    Object.assign(this, { lines, notes, changed });
  }

  get count() {
    return this.#all.size;
  }

  clear() {
    for (const item of [...this.#all]) this.#fade(item);
  }
  /** Nothing stays for good once the bar is away. */
  letGo() {
    for (const item of this.#all) if (item.keep) this.#leave(item, STAYS_MS);
  }

  #fade(item) {
    if (!this.#all.delete(item)) return;
    clearTimeout(item.timer);
    for (const el of item.els) el.animate({ opacity: 0 }, { duration: GONE_MS, fill: "forwards" }).finished.then(() => el.remove());
    setTimeout(() => this.changed(this.#all.size), GONE_MS);
  }
  #leave(item, ms) {
    clearTimeout(item.timer);
    item.timer = setTimeout(() => this.#fade(item), ms);
  }

  /** Shows it. Returns the path to draw along by hand, and for how long, or nothing. */
  draw(d) {
    if (d.verb === "clear") return void this.clear();
    if (d.verb === "erase") {
      for (const item of [...this.#all]) if (d.id ? item.id === d.id : touch(item.area, d.rect)) this.#fade(item);
      return;
    }
    for (const item of [...this.#all]) if (d.id && item.id === d.id) this.#fade(item);
    const item = { id: d.id, keep: d.keep, els: [] };
    this.#all.add(item);
    const c = color(d.color);
    const paint = { stroke: c, "stroke-width": d.width ?? INK[d.verb]?.width ?? 3.5 };
    let trace;
    const { rect: r, points, at, text } = d;
    if (r) {
      const round = Math.min(12, r.w / 3, r.h / 3);
      if (d.verb === "box") this.#shape(item, "rect", { x: r.x, y: r.y, width: r.w, height: r.h, rx: round, ...paint });
      else this.#shape(item, "ellipse", { cx: r.x + r.w / 2, cy: r.y + r.h / 2, rx: r.w / 2, ry: r.h / 2, ...paint });
      if (text) this.#note(item, "tag", text, { x: r.x + r.w / 2, y: r.y + r.h + 22 }, c, r);
    } else if (d.verb === "arrow") {
      const [line, head] = arrow(points, d.straight);
      this.#shape(item, "path", { d: line, ...paint });
      this.#shape(item, "path", { d: head, ...paint }).style.animationDelay = ".22s";
      if (text) this.#note(item, "tag", text, points[0], c);
    } else if (points) {
      const path = this.#shape(item, "path", { d: d.verb === "line" ? smoothPath(points.slice(0, 2)) : smoothPath(points), ...paint });
      if (d.verb === "marker") path.classList.add("marker");
      if (INK[d.verb]) {
        const ms = Math.min(6000, (path.getTotalLength() / (d.speed ?? INK[d.verb].speed)) * 1000);
        path.style.animationDuration = `${ms}ms`;
        path.style.animationTimingFunction = "linear";
        trace = { path, ms };
      }
    } else if (d.verb === "step") this.#note(item, "step", text ?? "", at, c, undefined, d.n);
    else if (text) this.#note(item, d.verb === "card" || d.verb === "text" ? d.verb : "tag", text, at, c);
    if (!item.els.length) return void this.#all.delete(item);
    item.area = r ?? box(points ?? [at]);
    if (!d.keep) this.#leave(item, d.ms ?? STAYS_MS + (text?.length ?? 0) * READ_MS + (trace?.ms ?? 0));
    this.changed(this.#all.size);
    return trace;
  }

  #shape(item, name, attributes) {
    const make = (cls) => {
      const el = document.createElementNS(SVG, name);
      for (const [k, v] of Object.entries({ ...attributes, pathLength: 1 })) el.setAttribute(k, v);
      if (cls) el.setAttribute("class", cls);
      item.els.push(el);
      this.lines.append(el);
      return el;
    };
    return make();
  }

  /** Words with a place, moved as little as it takes to keep them on the screen. */
  #note(item, kind, text, at, c, off, n) {
    const el = document.createElement("div");
    el.className = `note ${kind}`;
    el.style.setProperty("--c", c);
    el.style.setProperty("--on", on(c));
    if (n) el.append(Object.assign(document.createElement("b"), { textContent: n }));
    if (text) el.append(Object.assign(document.createElement("span"), { textContent: text }));
    item.els.push(el);
    this.notes.append(el);
    const { offsetWidth: w, offsetHeight: h } = el;
    let x = kind === "card" || kind === "text" ? at.x : kind === "step" ? at.x - 15 : at.x - w / 2;
    let y = kind === "card" || kind === "text" ? at.y : at.y - h / 2;
    if (off && y + h > innerHeight - EDGE) y = off.y - h - 8; // no room under it: over it
    x = Math.max(EDGE, Math.min(innerWidth - w - EDGE, x));
    y = Math.max(EDGE, Math.min(innerHeight - h - EDGE, y));
    el.style.left = `${Math.round(x)}px`;
    el.style.top = `${Math.round(y)}px`;
  }
}

function box(points) {
  const [xs, ys] = [points.map((p) => p.x), points.map((p) => p.y)];
  const [x, y] = [Math.min(...xs), Math.min(...ys)];
  return { x, y, w: Math.max(...xs) - x, h: Math.max(...ys) - y };
}
const touch = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w + 1 && a.y < b.y + b.h && b.y < a.y + a.h + 1;
