// Over everything, clicks pass through: the cursor, its ripples and drawings.
import { Spring, animator, reduced } from "./motion.js";
import { flight } from "./flight.js";
import { Pace, holdFor } from "./pace.js";
import { describe, isClick, isQuiet } from "./words.js";

const $ = (id) => document.getElementById(id);
const cursor = $("cursor");
const arrow = cursor.firstElementChild;
const press = new Spring(1, 0.22, 0.5);
const SVG = "http://www.w3.org/2000/svg";
const INK_STAYS_MS = 6000;

let at = { x: innerWidth / 2, y: 60 };
const pace = new Pace();
let trip = null;
let onLanding = [];
let chipTimer;

const wake = animator((dt, now) => {
  const pressing = press.step(dt);
  let speed = 0;
  let way = 0;
  if (trip) {
    trip.start ??= now;
    ({ speed, way, ...at } = trip.path.at(now - trip.start));
    if (now - trip.start >= trip.path.length) {
      trip = null;
      onLanding.splice(0).forEach((f) => f());
    }
  }
  cursor.style.transform = `translate(${at.x - 1}px, ${at.y - 1}px)`;
  // Stretches a little along its way, as anything quick seems to.
  arrow.style.transform = `scale(${press.value}) rotate(${way}rad) scale(${1 + speed * 0.22}, ${1 - speed * 0.12}) rotate(${-way}rad)`;
  return pressing || Boolean(trip) || press.velocity !== 0;
});

function fly(to) {
  cursor.classList.add("on");
  if (reduced.matches) at = to;
  else trip = { path: flight(at, to) };
  wake();
}

const landed = (f) => (trip ? onLanding.push(f) : f());

function click() {
  press.velocity = -9;
  wake();
  const r = document.createElement("div");
  r.className = "ripple";
  r.style.left = `${at.x}px`;
  r.style.top = `${at.y}px`;
  r.addEventListener("animationend", () => r.remove());
  document.body.append(r);
}

function chip(text) {
  $("chip").textContent = text;
  $("chip").classList.add("on");
  clearTimeout(chipTimer);
  chipTimer = setTimeout(() => $("chip").classList.remove("on"), 1500);
}

function rest() {
  pace.clear();
  document.body.classList.remove("working");
  $("chip").classList.remove("on");
  cursor.classList.remove("on");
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

eco.on("move", (to) => pace.busy || fly(to));
eco.on("ink", draw);
eco.on("event", ({ type, data }) => {
  if (type === "computer.commands") {
    document.body.classList.add("working");
    for (const step of data.steps.filter((s) => !isQuiet(s.line))) {
      pace.add(() => {
        if (step.at) fly(step.at);
        landed(() => {
          chip(describe(step.line));
          if (isClick(step.line)) click();
        });
        return holdFor(step);
      });
    }
  }
  if (type === "task.updated" && data.state !== "active" && data.state !== "queued") {
    pace.add(() => (rest(), 0));
  }
});
eco.on("rest", rest);
