// The catalogue a panel is made of. A part is data: it becomes elements here,
// and text stays text. `sheet` holds what the controls say and hears a press.
import { Spring, animator, clamp } from "./motion.js";
import { formula, isFormula } from "./formula.js";

const NS = "http://www.w3.org/2000/svg";
const COLORS = ["var(--blue)", "var(--green)", "var(--sun)", "var(--ink-3)"];

export function el(tag, className, ...inside) {
  const e = document.createElement(tag);
  if (className) e.className = className;
  e.append(...inside.filter((x) => x || x === 0));
  return e;
}
const svg = (tag, at = {}) => {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(at)) e.setAttribute(k, v);
  return e;
};
const path = (d) => {
  const s = svg("svg", { viewBox: "0 0 24 24" });
  s.append(svg("path", { d }));
  return s;
};

export const plain = (n, digits = 0) => (Number.isFinite(n) ? n.toLocaleString(undefined, { minimumFractionDigits: digits, maximumFractionDigits: digits }) : "–");
const short = (n) => (Number.isFinite(n) ? n.toLocaleString(undefined, { notation: Math.abs(n) >= 10_000 ? "compact" : "standard", maximumFractionDigits: Math.abs(n) < 10 ? 2 : Math.abs(n) >= 10_000 ? 1 : 0 }) : "–");
/** A currency sign belongs to the number, a word keeps its distance. */
const joined = (before, n, after) => `${before ?? ""}${n}${after ? (/^[\p{L}]{2,}/u.test(after) ? ` ${after}` : after) : ""}`;

/** A plain value, or a formula that is worked out again when a control moves. */
function amount(sheet, value, show) {
  if (!isFormula(value)) return show(value, false);
  let f;
  try {
    f = formula(value);
  } catch {
    return show(NaN, false);
  }
  sheet.follow(() => show(f(sheet.values), true));
}

function button(sheet, id, n, a, className = "do") {
  const b = el("button", `${className}${a.main ? " main" : ""}`, el("span", "", a.label));
  b.type = "button";
  b.addEventListener("click", () => sheet.press(id, n, Boolean(a.direct)));
  b.dataset.press = `${id}/${n}`;
  return b;
}
const buttons = (sheet, id, actions) => el("div", "actions", ...actions.map((a, n) => button(sheet, id, n, a)));

/** Bold and code marks go, bullets become dots. */
const tidy = (text) => text.replace(/\*\*|`/g, "").replace(/^(\s*)[-*] /gm, "$1• ").replace(/^#{1,4} /gm, "");

const MAKE = {
  text: ({ text, size }) => el("p", `text ${size ?? ""}`, tidy(text)),

  number(p, sheet) {
    const out = el("b", "figure");
    const note = el("small");
    const spring = new Spring(0, 0.45, 1);
    const write = () => (out.textContent = joined(p.before, plain(spring.value, p.digits), p.after));
    let from = 0;
    const tick = animator((dt) => {
      const on = spring.step(dt);
      const there = Math.abs(spring.target - spring.value) <= Math.abs(spring.target - from) * 0.02;
      if (there) spring.jump(spring.target); // never a figure that is nearly right
      write();
      return on && !there;
    });
    amount(sheet, p.number, (v) => {
      if (typeof v !== "number" || !Number.isFinite(v)) return void (out.textContent = typeof v === "string" ? joined(p.before, v, p.after) : "–");
      from = spring.value;
      spring.to(v);
      write();
      tick();
    });
    if (p.note !== undefined) amount(sheet, p.note, (v) => (note.textContent = typeof v === "number" ? short(v) : v));
    return el("div", "number", p.label && el("span", "label", p.label), out, p.note !== undefined && note);
  },

  row(p, sheet, id) {
    const top = el("div", "top", el("b", "", p.row), p.meta && el("time", "", p.meta));
    return el("div", "row", p.icon && el("span", "icon", p.icon), el("div", "body", top, p.text && el("p", "", tidy(p.text)), p.actions && buttons(sheet, id, p.actions)));
  },

  check(p, sheet, id) {
    const box = el("button", "box", path("m6 12.5 4 4 8-9"));
    box.type = "button";
    box.setAttribute("role", "checkbox");
    box.setAttribute("aria-label", p.check);
    const row = el("div", "check", box, el("div", "body", el("b", "", p.check), p.text && el("p", "", p.text)));
    const set = (done) => (row.classList.toggle("done", done), box.setAttribute("aria-checked", done));
    set(p.done);
    row.addEventListener("click", () => {
      const done = box.getAttribute("aria-checked") !== "true";
      set(done);
      if (done && p.actions) sheet.press(id, 0, Boolean(p.actions[0].direct), () => set(false));
    });
    return row;
  },

  table(p) {
    const t = el("table");
    p.table.forEach((cells, r) => {
      const tr = el("tr");
      cells.forEach((c, i) => {
        const cell = el(r === 0 ? "th" : "td", i === p.best && i > 0 ? "best" : "", c);
        tr.append(cell);
      });
      t.append(tr);
    });
    return el("div", "table", t);
  },

  slider(p, sheet, id) {
    const input = el("input");
    Object.assign(input, { type: "range", min: p.min, max: p.max, step: p.step, value: p.value });
    input.setAttribute("aria-label", p.label ?? p.slider);
    const digits = Math.min(3, (String(p.step).split(".")[1] ?? "").length);
    const out = el("output");
    const show = () => {
      const v = Number(input.value);
      out.textContent = joined(p.before, plain(v, Number.isInteger(v) && digits < 2 ? 0 : digits), p.after);
      input.style.setProperty("--at", clamp((v - p.min) / (p.max - p.min)));
    };
    show();
    input.addEventListener("input", () => {
      show();
      sheet.set(p.slider, Number(input.value));
      if (p.actions?.[0].direct) sheet.slide(id);
    });
    input.addEventListener("change", () => p.actions && (p.actions[0].direct ? sheet.slide(id) : sheet.press(id, 0, false)));
    sheet.values[p.slider] = p.value;
    return el("label", "slider", el("span", "label", p.label ?? p.slider), out, input);
  },

  choice(p, sheet, id) {
    const row = el("div", "choice");
    row.setAttribute("role", "radiogroup");
    row.setAttribute("aria-label", p.label ?? p.choice);
    const set = (value) => {
      for (const b of row.children) b.setAttribute("aria-checked", b.value === String(value));
      sheet.values[p.choice] = value;
    };
    for (const o of p.options) {
      const b = el("button", "", String(o));
      Object.assign(b, { type: "button", value: String(o) });
      b.setAttribute("role", "radio");
      b.addEventListener("click", () => {
        if (b.getAttribute("aria-checked") === "true") return;
        set(o);
        sheet.set(p.choice, o);
        if (p.actions) sheet.press(id, 0, Boolean(p.actions[0].direct));
      });
      row.append(b);
    }
    set(p.value);
    return el("div", "", p.label && el("span", "label", p.label), row);
  },

  field(p, sheet) {
    const box = el("textarea");
    box.value = p.value;
    box.rows = p.lines;
    box.spellcheck = true;
    box.setAttribute("aria-label", p.label ?? p.field);
    sheet.values[p.field] = p.value;
    box.addEventListener("input", () => sheet.set(p.field, box.value));
    return el("label", "field", p.label && el("span", "label", p.label), box);
  },

  buttons: (p, sheet, id) => buttons(sheet, id, p.actions),

  day(p) {
    const at = (t) => t.split(":").reduce((h, m) => Number(h) * 60 + Number(m));
    const now = new Date().getHours() * 60 + new Date().getMinutes();
    const rows = p.day.map(([from, to, what, where]) => {
      const e = el("li", at(to) < now && p.today ? "past" : "", el("time", "", from), el("i"), el("div", "body", el("b", "", what), el("p", "", [`until ${to}`, where].filter(Boolean).join(", "))));
      e.style.setProperty("--long", clamp((at(to) - at(from)) / 180, 0, 1));
      return e;
    });
    return el("ol", "day", ...rows);
  },

  song(p, sheet, id) {
    const bars = el("span", `bars ${p.playing ? "on" : ""}`, el("i"), el("i"), el("i"));
    const icons = ["M7 6v12M19 6.5v11L10 12Z", p.playing ? "M8.5 6v12M15.5 6v12" : "M8 5.5v13l11-6.5Z", "M17 6v12M5 6.5v11l9-5.5Z"];
    const keys = p.actions.map((a, n) => {
      const b = button(sheet, id, n, a, "key");
      b.title = a.label;
      b.setAttribute("aria-label", a.label);
      b.replaceChildren(path(icons[n]));
      return b;
    });
    return el("div", "song", el("div", "cover", bars), el("div", "body", el("b", "", p.song), el("p", "", [p.by, p.app].filter(Boolean).join(" · "))), el("div", "keys", ...keys));
  },

  // A picture, not markup: what is drawn in an <img> can't run or load anything.
  svg({ svg: source, label }) {
    const img = el("img", "drawing");
    const sized = /<svg[^>]*\sxmlns=/.test(source) ? source : source.replace("<svg", `<svg xmlns="${NS}"`);
    // No page around it, so no font of ours: the system's, not a serif.
    const styled = sized.replace("<svg", '<svg font-family="system-ui, -apple-system, sans-serif"');
    img.src = `data:image/svg+xml,${encodeURIComponent(/<svg[^>]*font-family/.test(source) ? sized : styled)}`;
    img.alt = label ?? "A drawing";
    return img;
  },

  chart: (p, sheet) => (p.chart === "donut" ? donut(p) : plot(p, sheet)),
};

const W = 372;
const H = 178;
const PAD = { left: 6, right: 10, top: 14, bottom: 22 };

/** Round numbers for an axis: 0, 500, 1,000 and never 0, 437, 874. */
function ticks(top) {
  if (!(top > 0)) return [0, 1];
  const raw = top / 3;
  const unit = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * unit).find((s) => s * 3 >= top) ?? raw;
  return [0, 1, 2, 3].map((i) => i * step);
}

function plot(p, sheet) {
  const root = svg("svg", { viewBox: `0 0 ${W} ${H}`, class: "plot" });
  const tip = el("div", "tip");
  const box = el("figure", "chart", root, tip);
  const names = p.names ?? [];
  let points = [];
  let xs = [];
  let spot = null;
  const [x0, x1, y0, y1] = [PAD.left, W - PAD.right, H - PAD.bottom, PAD.top];
  const lines = p.y?.map((y) => {
    try {
      return formula(y);
    } catch {
      return () => NaN;
    }
  });
  const edge = (v) => (isFormula(v) ? formula(v) : () => v);
  const ends = p.x?.map(edge);
  const say = (v) => joined(p.before, short(v), p.after);

  function draw() {
    let series;
    if (lines) {
      const [from, to] = ends.map((f) => f(sheet.values));
      const n = 60;
      xs = Array.from({ length: n + 1 }, (_, i) => from + ((to - from) * i) / n);
      series = lines.map((f) => xs.map((x) => f({ ...sheet.values, x })));
    } else {
      xs = p.data.map((r) => r[0]);
      series = p.data[0].slice(1).map((_, s) => p.data.map((r) => (isFormula(r[s + 1]) ? formula(r[s + 1])(sheet.values) : Number(r[s + 1]))));
    }
    const all = series.flat().filter(Number.isFinite);
    const low = Math.min(0, ...all);
    const marks = ticks(Math.max(...all, 0));
    const high = marks.at(-1);
    const y = (v) => y0 - ((v - low) / (high - low || 1)) * (y0 - y1);
    const bars = p.chart === "bar";
    const slot = (x1 - x0) / xs.length;
    const x = (i) => (bars ? x0 + slot * (i + 0.5) : x0 + ((x1 - x0) * i) / Math.max(1, xs.length - 1));
    const out = [];
    for (const m of marks) {
      out.push(svg("line", { x1: x0, x2: x1, y1: y(m), y2: y(m), class: m === 0 ? "base" : "grid" }));
      if (m > 0) out.push(Object.assign(svg("text", { x: x0, y: y(m) - 4, class: "tick" }), { textContent: say(m) }));
    }
    points = series.map((s) => s.map((v, i) => [x(i), y(v), v]));
    series.forEach((s, k) => {
      const color = COLORS[k % COLORS.length];
      if (bars) {
        const w = Math.min(34, (slot * 0.68) / series.length);
        s.forEach((v, i) => {
          if (!Number.isFinite(v)) return;
          const left = x(i) - (w * series.length) / 2 + w * k + 1;
          const h = Math.max(2, Math.abs(y(v) - y(0)));
          out.push(svg("rect", { x: left, y: Math.min(y(v), y(0)), width: w - 2, height: h, rx: Math.min(6, (w - 2) / 2), fill: color, class: "bar", style: `--i:${i}` }));
          if (s.length <= 8 && series.length === 1) out.push(Object.assign(svg("text", { x: x(i), y: y(v) - 5, class: "value", "text-anchor": "middle" }), { textContent: say(v) }));
        });
        return;
      }
      const drawn = points[k].filter(([, , v]) => Number.isFinite(v));
      if (!drawn.length) return;
      const d = drawn.map(([a, b], i) => `${i ? "L" : "M"}${a.toFixed(1)} ${b.toFixed(1)}`).join("");
      if (p.chart === "area" && k === 0) out.push(svg("path", { d: `${d}L${drawn.at(-1)[0]} ${y(0)}L${drawn[0][0]} ${y(0)}Z`, fill: color, class: "under" }));
      out.push(svg("path", { d, stroke: color, class: "line" }), svg("circle", { cx: drawn.at(-1)[0], cy: drawn.at(-1)[1], r: 4, fill: color }));
    });
    const every = Math.ceil(xs.length / (lines ? 4 : 7));
    const label = (i) => (typeof xs[i] === "number" ? short(xs[i]) : xs[i]);
    const at = lines ? [0, 15, 30, 45, 60] : xs.map((_, i) => i).filter((i) => i % every === 0);
    for (const i of at) {
      const anchor = bars ? "middle" : i === 0 ? "start" : i === xs.length - 1 ? "end" : "middle";
      out.push(Object.assign(svg("text", { x: x(i), y: H - 6, class: "tick", "text-anchor": anchor }), { textContent: label(i) + (i === at.at(-1) && p.xlabel ? ` ${p.xlabel}` : "") }));
    }
    root.replaceChildren(...out);
  }
  const point = (e) => {
    const r = root.getBoundingClientRect();
    const at = ((e.clientX - r.left) / r.width) * W;
    const i = points[0].reduce((best, [x], n) => (Math.abs(x - at) < Math.abs(points[0][best][0] - at) ? n : best), 0);
    spot?.remove();
    spot = svg("line", { x1: points[0][i][0], x2: points[0][i][0], y1: y1, y2: y0, class: "spot" });
    root.append(spot);
    const x = xs[i];
    tip.replaceChildren(el("b", "", (typeof x === "number" ? short(Math.round(x * 10) / 10) : x) + (p.xlabel ? ` ${p.xlabel}` : "")),
      ...points.map((s, k) => {
        const dot = el("i");
        dot.style.background = COLORS[k % COLORS.length];
        return el("span", "", dot, `${names[k] ? `${names[k]} ` : ""}${say(s[i][2])}`);
      }));
    tip.style.left = `${clamp(points[0][i][0] / W, 0.2, 0.8) * 100}%`;
    box.classList.add("over");
  };
  box.addEventListener("pointermove", point);
  box.addEventListener("pointerleave", () => (box.classList.remove("over"), spot?.remove()));
  if (lines || p.data.some((r) => r.slice(1).some(isFormula))) sheet.follow(draw);
  else draw();
  return el("div", "", p.label && el("span", "label", p.label), box, names.length > 1 && legend(names));
}

const legend = (names, values) =>
  el("div", "legend", ...names.map((n, k) => {
    const dot = el("i");
    dot.style.background = COLORS[k % COLORS.length];
    return el("span", "", dot, n, values && el("b", "", values[k]));
  }));

function donut(p) {
  const rows = p.data.slice(0, 4);
  const all = rows.reduce((s, r) => s + Math.max(0, Number(r[1]) || 0), 0) || 1;
  const root = svg("svg", { viewBox: "0 0 120 120", class: "donut" });
  let from = 0;
  rows.forEach(([, v], k) => {
    const part = Math.max(0, Number(v) || 0) / all;
    root.append(svg("circle", { cx: 60, cy: 60, r: 46, pathLength: 100, stroke: COLORS[k], "stroke-dasharray": `${Math.max(0, part * 100 - 1.6)} 100`, "stroke-dashoffset": -from * 100 }));
    from += part;
  });
  return el("div", "", p.label && el("span", "label", p.label), el("div", "round-chart", root, legend(rows.map((r) => r[0]), rows.map((r) => joined(p.before, short(Number(r[1])), p.after)))));
}

/** One part as an element. A label of its own is shown where the part has none. */
export function make(part, sheet) {
  const { id, kind } = part;
  const inside = MAKE[kind]?.(part, sheet, id) ?? el("p", "text", "");
  const own = ["number", "slider", "choice", "field", "chart", "svg"].includes(kind);
  const e = el("section", `part ${kind}-part ${part.tone ?? ""}`, !own && part.label && el("span", "label", part.label), inside);
  e.dataset.id = id;
  return e;
}
/** Some need more room than a phone's width. */
export const isWide = (p) => (p.kind === "table" && p.table[0].length > 3) || (p.kind === "svg" && p.svg.length > 1500);
