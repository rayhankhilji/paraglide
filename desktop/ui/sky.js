// Over everything, clicks pass through: the cursor and its drawings.
import { Glider } from "./glider.js";
import { isClick, isQuiet } from "./words.js";

const $ = (id) => document.getElementById(id);
const SVG = "http://www.w3.org/2000/svg";
const INK_STAYS_MS = 6000;
const CLICK_SHOWS_MS = 70;

const glider = new Glider($("glider"));
glider.place({ x: innerWidth / 2, y: 60 });
let steps = [];
let running = false;

/** One step after another, as fast as they can still be seen. */
async function follow() {
  if (running) return;
  running = true;
  while (steps.length) {
    const step = steps.shift();
    if (step === "rest") rest();
    else {
      if (step.at) await glider.fly(step.at);
      if (!isClick(step.line)) continue;
      glider.click();
      await new Promise((ok) => setTimeout(ok, CLICK_SHOWS_MS));
    }
  }
  running = false;
}

function rest() {
  steps = [];
  document.body.classList.remove("working");
  glider.hide();
}

function draw({ shape, params: p, color, ttl_ms }) {
  if (shape === "clear") return $("ink").replaceChildren();
  const make = (name, a) => {
    const el = document.createElementNS(SVG, name);
    for (const [k, v] of Object.entries(a)) el.setAttribute(k, v);
    return el;
  };
  const el =
    shape === "circle" ? make("circle", { cx: p.x, cy: p.y, r: p.r, pathLength: 1 })
    : shape === "rect" ? make("rect", { x: p.x, y: p.y, width: p.w, height: p.h, rx: 8, pathLength: 1 })
    : shape === "text" ? make("text", { x: p.x, y: p.y })
    : make("path", { pathLength: 1, d: arrowPath(p, shape === "arrow") });
  if (shape === "text") el.textContent = p.text;
  if (/^#[0-9a-f]{6}$/i.test(color ?? "")) el.style[shape === "text" ? "fill" : "stroke"] = color;
  $("ink").append(el);
  setTimeout(() => {
    el.style.opacity = 0;
    setTimeout(() => el.remove(), 300);
  }, ttl_ms ?? INK_STAYS_MS);
}

function arrowPath({ x1, y1, x2, y2 }, head) {
  const way = Math.atan2(y2 - y1, x2 - x1);
  const wing = (turn) => `${x2 - 14 * Math.cos(way + turn)} ${y2 - 14 * Math.sin(way + turn)}`;
  return `M${x1} ${y1}L${x2} ${y2}${head ? `M${wing(0.5)}L${x2} ${y2}L${wing(-0.5)}` : ""}`;
}

// Where a step will land is known before it is allowed: set off at once.
eco.on("move", (to) => running || glider.fly(to));
eco.on("ink", draw);
eco.on("event", ({ type, data }) => {
  if (type === "computer.commands") {
    document.body.classList.add("working");
    steps.push(...data.steps.filter((s) => !isQuiet(s.line)));
    follow();
  }
  if (type === "task.updated" && data.state !== "active" && data.state !== "queued") {
    steps.push("rest");
    follow();
  }
});
eco.on("rest", rest);
