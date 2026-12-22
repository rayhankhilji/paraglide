// Over everything, clicks pass through: the cursor and what it draws.
import { Glider } from "./glider.js";
import { Ink } from "./ink.js";
import { isClick, isQuiet } from "./words.js";

const $ = (id) => document.getElementById(id);
const CLICK_SHOWS_MS = 70;
const PEN_LIFTS_MS = 40;

const glider = new Glider($("glider"));
glider.place({ x: innerWidth / 2, y: 60 });
const ink = new Ink($("lines"), $("notes"), (left) => eco.send("inked", left));
let steps = [];
let running = false;
let turn = 0; // goes up when everything in progress is dropped

/** Where the pen goes to begin with. */
const start = ({ rect, points, at }) => (points ? points[0] : rect ? { x: rect.x + rect.w, y: rect.y + rect.h } : at);

/** The cursor writes: it follows the line as it appears. */
function write({ path, ms }) {
  const mine = turn;
  const [long, from] = [path.getTotalLength(), performance.now()];
  return new Promise((done) => {
    const go = (now) => {
      const k = Math.min(1, (now - from) / ms);
      if (mine !== turn) return done();
      glider.place(path.getPointAtLength(long * k));
      glider.wake();
      if (k < 1) requestAnimationFrame(go);
      else done();
    };
    requestAnimationFrame(go);
  });
}

/** One step after another, as fast as they can still be seen. */
async function follow() {
  if (running) return;
  running = true;
  while (steps.length) {
    const step = steps.shift();
    if (step === "rest") glider.hide();
    else if (step.verb) {
      const at = start(step);
      if (at) await glider.fly(at);
      const trace = ink.draw(step);
      if (trace) await write(trace);
      else await new Promise((ok) => setTimeout(ok, PEN_LIFTS_MS));
    } else {
      if (step.at) await glider.fly(step.at);
      if (!isClick(step.line)) continue;
      glider.click();
      await new Promise((ok) => setTimeout(ok, CLICK_SHOWS_MS));
    }
  }
  running = false;
}

function rest() {
  turn++;
  steps = [];
  glider.hide();
}

// Where a step will land is known before it is allowed: set off at once.
eco.on("move", (to) => running || glider.fly(to));
eco.on("draw", (d) => {
  steps.push(d);
  follow();
});
eco.on("event", ({ type, data }) => {
  if (type === "computer.commands") {
    steps.push(...data.steps.filter((s) => !s.draws && !isQuiet(s.line)));
    follow();
  }
  if (type === "task.updated" && data.state !== "active" && data.state !== "queued") {
    steps.push("rest");
    follow();
  }
});
eco.on("rest", rest);
// Something new was asked, or everything was stopped: a clean screen.
eco.on("wipe", () => (rest(), ink.clear()));
eco.on("away", () => ink.letGo());
eco.on("setup", ({ trail }) => (glider.trail = trail ? 70 : 0));
