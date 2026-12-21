// One piece of glass that changes shape: globe, question, progress, permission.
import { Spring, animator, clamp, swapText } from "./motion.js";
import { Pace, holdFor } from "./pace.js";
import { describe, isQuiet, question } from "./words.js";

const $ = (id) => document.getElementById(id);
const glass = $("glass");
const bars = [...document.querySelectorAll("#wave i")];
const SEED = 56;
const WIDE = 460;
const REPLY_STAYS_MS = 9000;
const DONE_STAYS_MS = 1600;

const size = { w: new Spring(SEED), h: new Spring(SEED), lift: new Spring(-90, 0.42, 0.82), scale: new Spring(0.6, 0.42, 0.8) };
let state = "seed";
let live = "";
let level = 0;
let confirm = null;
let shown = false;
const pace = new Pace();
let timers = {};

const wake = animator((dt) => {
  const moving = Object.values(size).map((s) => s.step(dt)).some(Boolean);
  const h = size.h.value;
  glass.style.width = `${size.w.value}px`;
  glass.style.height = `${h}px`;
  glass.style.borderRadius = `${Math.min(h / 2, 28)}px`;
  glass.style.transform = `translateY(${size.lift.value}px) scale(${size.scale.value})`;
  if (live === "listening") drawWave(performance.now());
  if (confirm) countDown();
  return moving || live === "listening" || Boolean(confirm);
});

function drawWave(now) {
  glass.style.setProperty("--level", level.toFixed(3));
  // Middle bars move most; each has its own beat, so it never looks looped.
  bars.forEach((b, i) => {
    const beat = 0.55 + 0.45 * Math.sin(now / (92 + 23 * i) + i * 1.9);
    b.style.height = `${5 + 23 * clamp(level * 1.6) * beat * (i % 3 ? 1 : 0.66)}px`;
  });
}

function countDown() {
  const left = clamp((confirm.until - performance.now()) / confirm.length);
  $("ring").style.setProperty("--left", left);
  if (left === 0) answer(false);
}

function shape(next, w, h) {
  state = next;
  glass.dataset.state = next;
  size.w.to(w);
  size.h.to(h);
  $("reply").style.top = `${h + 24}px`; // never over a question
  room();
  wake();
}

/** How much of the window is in use. */
const room = () => eco.send("tall", state === "confirm" || $("reply").classList.contains("on"));

function closeReply() {
  $("reply").classList.remove("on");
  setTimeout(room, 300);
}

function measureStatus(text) {
  const c = (measureStatus.c ??= document.createElement("canvas").getContext("2d"));
  c.font = '16px "Google Sans Flex"';
  return Math.min(300, c.measureText(text).width);
}

function run(kind, text) {
  live = kind;
  glass.dataset.live = kind;
  swapText($("status"), text);
  shape("run", 56 + measureStatus(text) + (kind === "listening" ? 44 : 14) + 48, SEED);
}

function ask() {
  live = "";
  glass.dataset.live = "";
  shape("ask", WIDE, SEED);
  $("text").focus();
}

function show() {
  clearTimeout(timers.hide);
  if (!shown) {
    shown = true;
    size.lift.jump(-90);
    size.scale.jump(0.6);
    size.w.jump(SEED);
    size.h.jump(SEED);
    shape("seed", SEED, SEED);
    size.lift.to(0);
    size.scale.to(1);
    wake();
    timers.open = setTimeout(ask, 190);
  } else if (state === "seed") ask();
}

function hide() {
  shown = false;
  clearTimeout(timers.open);
  if (live === "listening") {
    listen(false);
    eco.send("stop");
  }
  closeReply();
  shape("seed", SEED, SEED);
  timers.hide = setTimeout(() => {
    size.lift.to(-90, 0.36, 1);
    size.scale.to(0.6, 0.36, 1);
    wake();
    timers.hide = setTimeout(() => eco.send("hidden"), 260);
  }, 170);
}

function reply(text) {
  const el = $("reply");
  el.replaceChildren(...text.split(/(?<=\s)/).map((word, i) => {
    const s = document.createElement("span");
    s.textContent = word;
    s.style.animationDelay = `${Math.min(i * 24, 1400)}ms`;
    return s;
  }));
  el.classList.add("on");
  room();
  clearTimeout(timers.reply);
  timers.reply = setTimeout(closeReply, REPLY_STAYS_MS + text.length * 30);
}

function answer(approved) {
  if (!confirm) return;
  eco.send("confirm", { confirm_id: confirm.id, approved });
  confirm = null;
  run("working", approved ? "On it" : "Skipped that");
}

// ---- voice

let mic = null;

async function listen(on) {
  if (!on) {
    mic?.stop();
    mic = null;
    level = 0;
    return;
  }
  closeReply();
  run("waiting", "Getting ready");
  const problem = await eco.invoke("ready");
  if (live !== "waiting") return;
  if (problem) {
    ask();
    return reply(problem);
  }
  run("listening", "Listening");
  const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } }).catch(() => null);
  if (!stream) {
    ask();
    return reply("Paraglide can't use the microphone. Allow it for EcoGPT in your system's privacy settings, or type instead.");
  }
  const context = new AudioContext({ sampleRate: 24000 });
  const close = () => {
    for (const t of stream.getTracks()) t.stop();
    context.close();
  };
  if (live !== "listening") return close();
  mic = { stop: close };
  await context.audioWorklet.addModule("pcm.js");
  const node = new AudioWorkletNode(context, "pcm");
  node.port.onmessage = ({ data }) => {
    level = Math.max(data.peak, level * 0.86);
    eco.send("audio", data.pcm);
  };
  context.createMediaStreamSource(stream).connect(node);
}

async function finishTalking() {
  listen(false);
  run("thinking", "Thinking");
  if (await eco.invoke("audio-end")) return;
  ask();
  reply("Paraglide didn't catch that. Try again.");
}

function halt() {
  pace.clear();
  listen(false);
  if (confirm) answer(false);
  eco.send("stop");
  ask();
}

// ---- the user

$("text").addEventListener("input", (e) => glass.classList.toggle("typed", e.target.value.trim() !== ""));
document.querySelector("form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const text = $("text").value.trim();
  if (!text) return;
  closeReply();
  run("thinking", "Thinking");
  const problem = await eco.invoke("ask", text);
  if (problem != null) {
    ask();
    return problem && reply(problem);
  }
  $("text").value = "";
  glass.classList.remove("typed");
});
$("mic").addEventListener("click", () => listen(true));
$("stop").addEventListener("click", () => {
  if (live === "listening") finishTalking();
  else halt();
});
$("yes").addEventListener("click", () => answer(true));
$("no").addEventListener("click", () => answer(false));
addEventListener("keydown", (e) => {
  if (e.key !== "Escape") return;
  if (confirm) answer(false);
  else if (state === "run") $("stop").click();
  else hide();
});

// Clicks beside the glass belong to the app underneath.
let over = false;
addEventListener("mousemove", (e) => {
  const now = e.target !== document.body && e.target !== document.documentElement;
  if (now !== over) eco.send("over", (over = now));
});

// ---- the engine

// The shortcut opens it, stops it, or puts it away.
eco.on("toggle", () => {
  if (!shown) return show();
  if (state === "run" || state === "confirm") return halt();
  hide();
});
eco.on("setup", ({ voice }) => ($("mic").hidden = !voice));
eco.on("note", reply);
eco.on("off", () => {
  if (live === "listening") listen(false);
  confirm = null;
  if (shown && state !== "ask" && state !== "seed") ask();
});
eco.on("problem", (text) => {
  pace.clear();
  confirm = null;
  ask();
  reply(text);
});
eco.on("event", ({ type, data }) => {
  if (type === "say") return reply(data.text);
  if (type === "confirm.request") {
    confirm = { id: data.confirm_id, length: data.countdown_s * 1000, until: performance.now() + data.countdown_s * 1000 };
    closeReply();
    $("ask-what").textContent = question(data.summary);
    glass.dataset.live = live = "";
    shape("confirm", WIDE, 90 + $("ask-what").offsetHeight);
    if (document.hasFocus()) $("no").focus();
    return;
  }
  // Answered some other way, or the task ended under it: the question goes.
  const over = type === "task.updated" && (data.state === "done" || data.state === "stopped");
  if (confirm && (over || (type === "computer.safety.finished" && data.withdrawn))) {
    confirm = null;
    run("working", "Working");
  }
  if (confirm || live === "listening") return;
  if (type === "computer.commands") {
    for (const step of data.steps.filter((s) => !isQuiet(s.line))) {
      pace.add(() => (state === "run" && live !== "listening" && run("working", describe(step.line)), holdFor(step)));
    }
    return;
  }
  if (type === "computer.label.updated" && data.label === "Thinking" && !pace.busy) return run("thinking", "Thinking");
  if (over && state === "run") {
    const how = data.state === "done" ? "done" : "stopped";
    pace.add(() => {
      if (state !== "run" || live === "listening") return 0;
      run(how, how === "done" ? "Done" : "Stopped");
      setTimeout(() => live === how && ask(), DONE_STAYS_MS);
      return 0;
    });
  }
});
