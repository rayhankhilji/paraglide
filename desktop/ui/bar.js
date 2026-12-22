// One piece of glass that changes shape: a question, a list of apps, what
// Paraglide is doing, what it hears, and what it needs a yes for.
import { barLight } from "./horizon.js";
import { Spring, animator, clamp, swapText } from "./motion.js";
import { Mic, Speaker } from "./speech.js";
import { describe, isQuiet, question } from "./words.js";

const $ = (id) => document.getElementById(id);
const glass = $("glass");
document.body.className = eco.platform;
const dark = matchMedia("(prefers-color-scheme: dark)");
const LIGHT_PX = 150;
const HOME_Y = 124; // where it opens
const DOCK_Y = 10; // where it works, out of the way
const HEAD = { ask: 64, run: 48 };
const GLOBE = { ask: [15, 16, 32], run: [13, 13, 22], listen: [15, 16, 32], confirm: [15, 16, 32] };
const DONE_STAYS_MS = 900;
const REPLY_STAYS_MS = 14_000;
const SPOKE = 0.035; // louder than a quiet room
const PAUSE_MS = 1000; // this much silence ends a sentence
const NOBODY_MS = 9000;

const size = { w: new Spring(640), h: new Spring(64), y: new Spring(HOME_Y), show: new Spring(0, 0.2, 0.9), gx: new Spring(15), gy: new Spring(16), gs: new Spring(32) };
for (const k of ["w", "h", "y", "gx", "gy", "gs"]) Object.assign(size[k], { response: 0.26, damping: 0.84 });
const glow = { power: new Spring(0, 0.4, 1), level: new Spring(0, 0.14, 1), gold: new Spring(0, 0.35, 1) };
const light = barLight($("light"));

let state = "ask";
let live = ""; // busy, done
let shown = false;
let docked = false;
let more = null; // hits, reply
let confirm = null;
let hits = [];
let chosen = 0;
let typing = 0;
let talking = false; // a conversation: it listens again after it answers
let realtime = false; // the model itself hears and speaks
let hearing = null;
let speaking = 0; // things being said aloud
let working = false; // a task is on
let can = { mic: false, talk: false };
const timers = {};
const mic = new Mic();
const speaker = new Speaker();

// ---- drawing

const wake = animator((dt, now) => {
  const moving = Object.values(size).map((s) => s.step(dt)).some(Boolean);
  const shining = Object.values(glow).map((s) => s.step(dt)).some(Boolean) || glow.power.value > 0.01;
  const { w, h, y, show, gx, gy, gs } = size;
  glass.style.width = `${w.value}px`;
  glass.style.height = `${h.value}px`;
  glass.style.borderRadius = `${Math.min(h.value / 2, 26)}px`;
  glass.style.opacity = clamp(show.value);
  glass.style.transform = `translate(-50%, ${y.value - (1 - show.value) * 14}px) scale(${0.95 + 0.05 * show.value})`;
  const globe = `translate(${gx.value}px, ${gy.value}px) scale(${gs.value / 32})`;
  for (const id of ["globe", "orbit"]) Object.assign($(id).style, { transform: globe, transformOrigin: "0 0" });
  glass.classList.toggle("lit", shining);
  if (shining) {
    Object.assign($("light").style, { width: `${w.value}px`, height: `${LIGHT_PX}px` });
    light.draw(w.value, LIGHT_PX, { t: (now / 1000) % 1000, scale: devicePixelRatio, power: glow.power.value, level: clamp(glow.level.value), gold: clamp(glow.gold.value), dark: dark.matches ? 1 : 0 });
  }
  if (confirm) countDown(now);
  if (moving) room();
  return moving || shining || Boolean(confirm);
});

/** Linux can't watch the mouse through a window: there it is cut to size. */
function room() {
  if (eco.platform !== "linux") return;
  const [w, h, y] = [size.w, size.h, size.y].map((s) => Math.max(s.value, s.target));
  eco.send("room", [{ x: Math.round((innerWidth - w) / 2 - 20), y: 0, width: Math.round(w + 40), height: Math.round(y + h + 30) }]);
}

function shape(next, width) {
  state = next;
  glass.dataset.state = next;
  glass.dataset.live = live;
  glass.style.setProperty("--w", `${width}px`);
  const head = HEAD[next] ?? document.querySelector(`[data-for=${next}]`).offsetHeight;
  $("more").style.top = `${head}px`;
  $("more").classList.toggle("on", Boolean(more));
  size.w.to(width);
  size.h.to(head + (more ? $("inner").offsetHeight : 0));
  size.y.to(docked ? DOCK_Y : HOME_Y);
  [size.gx, size.gy, size.gs].forEach((s, i) => s.to(GLOBE[next][i]));
  glow.power.to(live === "busy" || next === "listen" || next === "confirm" || speaking ? 1 : 0);
  if (next === "confirm") glow.gold.to(0.9);
  else if (live !== "done") glow.gold.to(0);
  if (next !== "listen" && !speaking) glow.level.to(0);
  wake();
}

const reshape = () => shape(state, size.w.target);

function run(kind, text) {
  live = kind;
  if (more?.kind === "hits") more = null; // what it said stays, under what it does
  docked = true;
  swapText($("status"), text);
  if (kind === "done") {
    glow.gold.jump(1);
    glow.power.jump(1);
    glow.gold.to(0, 0.9, 1);
  }
  const words = $("status").lastElementChild.offsetWidth;
  shape("run", Math.max(more ? 460 : 0, 48 + words + (kind === "done" ? 12 + 29 + 7 : 12 + 34 + 7)));
}

function ask() {
  live = "";
  shape("ask", more?.kind === "reply" ? 560 : 640);
}

function countDown(now) {
  const left = clamp((confirm.until - now) / confirm.length);
  $("ring").style.setProperty("--left", left);
  if (left === 0) answer(false);
}

// ---- coming and going

function show() {
  clearTimeout(timers.hide);
  clearTimeout(timers.reply);
  if (!shown) {
    shown = true;
    docked = false;
    more = null;
    $("text").value = "";
    glass.classList.remove("typed");
    for (const [k, v] of [["w", 640], ["h", 64], ["y", HOME_Y]]) size[k].jump(v);
    size.show.to(1);
  }
}

function open() {
  show();
  ask();
  $("text").focus();
}

function hide() {
  if (!shown) return;
  shown = false;
  quiet();
  clearTimeout(timers.reply);
  confirm = null;
  size.show.to(0);
  glow.power.to(0);
  wake();
  timers.hide = setTimeout(() => {
    more = null;
    eco.send("hidden");
  }, 150);
}

/** Stop listening and speaking. */
function quiet() {
  if (realtime) eco.invoke("talk", false);
  talking = realtime = working = false;
  speaking = 0;
  hearing = null;
  mic.close();
  speaker.hush();
  eco.send("deafen");
}

function halt() {
  quiet();
  if (confirm) answer(false);
  eco.send("stop");
  eco.send("focus");
  ask();
  $("text").focus();
}

// ---- what it finds, and what it says

const ICONS = {
  ask: "M12 3.5l1.9 5.1a2.4 2.4 0 0 0 1.5 1.5l5.1 1.9-5.1 1.9a2.4 2.4 0 0 0-1.5 1.5L12 20.5l-1.9-5.1a2.4 2.4 0 0 0-1.5-1.5L3.5 12l5.1-1.9a2.4 2.4 0 0 0 1.5-1.5Z",
  site: "M12 3.5a8.5 8.5 0 1 0 0 17 8.5 8.5 0 0 0 0-17ZM3.8 12h16.4M12 3.5c2.2 2.3 3.3 5.1 3.3 8.5s-1.1 6.2-3.3 8.5c-2.2-2.3-3.3-5.1-3.3-8.5s1.1-6.2 3.3-8.5Z",
};

function row({ icon, kind, name, hint }, i) {
  const el = document.createElement("button");
  el.className = "hit";
  el.type = "button";
  el.setAttribute("role", "option");
  el.innerHTML = icon ? "<img alt=''><b></b><small></small>" : `<svg viewBox="0 0 24 24"><path d="${ICONS[kind]}"/></svg><b></b><small></small>`;
  if (icon) el.firstChild.src = icon;
  el.querySelector("b").textContent = name;
  el.querySelector("small").textContent = hint;
  el.addEventListener("pointermove", () => choose(i));
  el.addEventListener("click", () => (choose(i), submit()));
  return el;
}

function choose(i) {
  chosen = clamp(i, 0, hits.length - 1);
  document.querySelectorAll(".hit").forEach((el, n) => el.setAttribute("aria-selected", n === chosen));
}

async function suggest() {
  const text = $("text").value.trim();
  const mine = ++typing;
  glass.classList.toggle("typed", text !== "");
  const found = text ? await eco.invoke("search", text) : [];
  if (mine !== typing || state !== "ask") return;
  hits = found.map((h, i) => ({ kind: "site", ...h, i, hint: h.site ? "Website" : "Open" }));
  if (hits.length) hits.push({ kind: "ask", name: text, hint: "Ask Paraglide" });
  if (hits.length) {
    $("inner").replaceChildren(...hits.map(row));
    more = { kind: "hits" };
    choose(0);
  } else more = null;
  ask();
}

function reply(text, fix) {
  const box = document.createElement("div");
  box.id = "say";
  box.append(...text.split(/(?<=\s)/).map((word, i) => {
    const s = document.createElement("span");
    s.textContent = word;
    s.style.animationDelay = `${Math.min(i * 12, 500)}ms`;
    return s;
  }));
  $("inner").replaceChildren(box);
  if (fix) {
    const b = document.createElement("button");
    b.id = "fix";
    b.className = "button main";
    b.textContent = { permissions: "Fix permissions", model: "Set it up", speech: "Open Settings", dictation: "Open Settings", microphone: "Open Settings" }[fix];
    b.addEventListener("click", () => (eco.send("fix", fix === "microphone" ? "voice" : fix), hide()));
    $("inner").append(b);
  }
  more = { kind: "reply" };
  clearTimeout(timers.reply);
  if (!fix) timers.reply = setTimeout(() => state === "ask" && !$("text").value && hide(), REPLY_STAYS_MS + text.length * 45);
}

function problem(text, fix) {
  quiet();
  confirm = null;
  more = null;
  if (text) reply(text, fix);
  ask();
}

// ---- asking

async function submit(said) {
  const hit = said === undefined && more?.kind === "hits" ? hits[chosen] : null;
  const text = said ?? $("text").value.trim();
  if (!text) return;
  typing++;
  if (hit && hit.kind !== "ask") {
    eco.invoke("open", hit.i);
    return hide();
  }
  $("text").value = "";
  glass.classList.remove("typed");
  more = null;
  working = true;
  run("busy", "On it");
  const got = await eco.invoke("ask", text);
  if (got.stopped || !shown) return;
  if (got.opened) {
    working = false;
    run("done", `Opened ${got.opened}`);
    return finish();
  }
  if ("problem" in got) {
    $("text").value = talking ? "" : text;
    glass.classList.toggle("typed", !talking);
    problem(got.problem, got.fix);
  }
}

/** After a task: listen again, or leave. */
function finish() {
  clearTimeout(timers.done);
  timers.done = setTimeout(() => {
    if (!shown || live !== "done") return;
    if (talking) return void (realtime || speaking || listen());
    if (more?.kind === "reply") ask();
    else hide();
  }, DONE_STAYS_MS);
}

function answer(approved) {
  if (!confirm) return;
  eco.send("confirm", { confirm_id: confirm.id, approved });
  confirm = null;
  goOn(approved ? "On it" : "Skipping that");
}

/** The question is out of the way: back to the task, or the conversation. */
function goOn(text) {
  if (!realtime) return run("busy", text);
  live = "";
  shape("listen", 520);
  words(text, true);
}

// ---- listening

function words(text, small) {
  $("words").classList.toggle("hint", small);
  $("words").replaceChildren(text);
  if (state === "listen") shape("listen", 520);
}

async function listen() {
  show();
  more = null;
  live = "";
  $("send").hidden = realtime; // live, it knows by itself when you are done
  const mine = (hearing = { since: 0, loud: 0, said: 0, text: "" });
  words("Listening", true);
  shape("listen", 520);
  const [problemNow, works] = await Promise.all([realtime ? null : eco.invoke("listen"), mic.open((d) => mine === hearing && hear(d))]);
  if (mine !== hearing) return;
  if (problemNow) return problem(problemNow.problem, problemNow.fix);
  if (!works) problem("EcoGPT can't use the microphone yet.", "microphone");
}

function hear({ pcm, peak }) {
  const now = performance.now();
  hearing.since ||= now; // not before: macOS may first have asked for the microphone
  eco.send("audio", pcm);
  glow.level.to(clamp(peak * 2.4));
  wake();
  if (realtime) return;
  if (peak > SPOKE) {
    hearing.loud = now;
    hearing.spoke = true;
  }
  if (hearing.spoke && now - hearing.loud > PAUSE_MS && now - hearing.said > PAUSE_MS * 0.8) heardAll();
  else if (!hearing.spoke && now - hearing.since > NOBODY_MS) hide();
}

/** The sentence is over: the last words come back from the recognizer. */
function heardAll() {
  if (!hearing || realtime) return;
  hearing = null;
  mic.close();
  eco.send("listened");
  more = null;
  run("busy", "Thinking");
}

async function talk() {
  if (talking) return halt();
  talking = true;
  show();
  words("Listening", true);
  shape("listen", 520);
  const got = await eco.invoke("talk", true);
  if (!talking) return;
  if (got.problem) return problem(got.problem, got.fix);
  realtime = got.live;
  listen();
}

async function speak(text) {
  mic.close();
  hearing = null;
  speaking++;
  reply(text);
  if (working) run("busy", $("status").dataset.text ?? "On it");
  else ask();
  let beat = 0.4;
  const pulse = setInterval(() => (glow.level.to(0.15 + beat * Math.random()), wake()), 90);
  await speaker.say(text, () => (beat = 0.55));
  clearInterval(pulse);
  speaking = Math.max(0, speaking - 1);
  if (speaking) return;
  glow.level.to(0);
  if (talking && shown && !realtime && !working && state !== "listen") listen();
}

// ---- the user

$("text").addEventListener("input", suggest);
$("text").addEventListener("pointerdown", () => {
  clearTimeout(timers.reply);
  eco.send("focus");
});
document.querySelector("form").addEventListener("submit", (e) => (e.preventDefault(), submit()));
$("mic").addEventListener("click", () => listen());
$("talk").addEventListener("click", talk);
$("stop").addEventListener("click", halt);
$("cancel").addEventListener("click", () => (quiet(), hide()));
$("send").addEventListener("click", heardAll);
$("yes").addEventListener("click", () => answer(true));
$("no").addEventListener("click", () => answer(false));
addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    if (confirm) answer(false);
    else if (state === "run") halt();
    else hide();
  }
  if (more?.kind === "hits" && (e.key === "ArrowDown" || e.key === "ArrowUp")) {
    e.preventDefault();
    choose(chosen + (e.key === "ArrowDown" ? 1 : -1));
  }
});
// Clicking anywhere else puts it away, unless it has something to do or show.
addEventListener("blur", () => state === "ask" && more?.kind !== "reply" && !speaking && shown && hide());

// Clicks beside the glass belong to the app underneath.
let over = false;
addEventListener("mousemove", (e) => {
  const now = e.target !== document.body && e.target !== document.documentElement;
  if (now !== over) eco.send("over", (over = now));
});

// ---- the engine

// The shortcut opens it, stops it, or puts it away.
eco.on("toggle", () => {
  if (!shown) return open();
  if (state !== "ask" || speaking) return halt();
  hide();
});
eco.on("talk", talk);
eco.on("fill", (text) => {
  open();
  $("text").value = text;
  suggest();
});
// The pointer was Paraglide's for a moment: look again where it is.
eco.on("settle", () => (over = false));
eco.on("setup", (it) => {
  can = it;
  $("mic").hidden = !can.mic;
  $("talk").hidden = !can.talk;
  $("talk").title = can.speak ? `Talk with Paraglide  ${can.speak}` : "Talk with Paraglide";
});
eco.on("heard", ({ text, final }) => {
  if (!final) {
    if (!hearing || text === hearing.text) return;
    Object.assign(hearing, { text, said: performance.now(), spoke: true });
    return words(text, false);
  }
  hearing = null;
  mic.close();
  if (!shown) return;
  if (text.trim()) submit(text.trim());
  else if (talking) listen();
  else problem("Paraglide didn't catch that. Try again, or type it.");
});
eco.on("deaf", ({ retry, problem: why, fix }) => (retry ? listen() : problem(why, fix)));
eco.on("voice", (pcm) => {
  if (!realtime) return;
  glow.level.to(clamp(speaker.play(pcm) * 1.6));
  wake();
});
eco.on("note", (text) => {
  if (!shown || confirm) return;
  reply(text);
  if (state === "run") run(live, $("status").dataset.text);
  else ask();
});
eco.on("off", () => {
  if (!shown) return;
  confirm = null;
  if (state === "run") ask();
});
eco.on("problem", ({ text, fix }) => shown && problem(text, fix));

const isOver = (d) => d.state === "done" || d.state === "stopped";
eco.on("event", ({ type, data }) => {
  if (!shown) return;
  if (type === "live.state" && !data.on && realtime) {
    // The realtime service turned it down: talk the ordinary way instead.
    realtime = false;
    return can.mic ? listen() : problem(`Speech isn't available right now. ${data.error ?? ""}`.trim());
  }
  if (type === "say" && !realtime) {
    if (talking) return speak(data.text);
    reply(data.text);
    return working ? run("busy", $("status").dataset.text ?? "On it") : ask();
  }
  if (type === "confirm.request") {
    const length = data.countdown_s * 1000;
    confirm = { id: data.confirm_id, length, until: performance.now() + length };
    $("ask-what").textContent = question(data.summary);
    live = "";
    more = null;
    docked = true;
    return shape("confirm", 460);
  }
  // Answered some other way, or the task ended under it: the question goes.
  const ended = type === "task.updated" && isOver(data);
  if (ended) working = false;
  if (confirm && (ended || (type === "computer.safety.finished" && data.withdrawn))) {
    confirm = null;
    goOn("Working");
  }
  if (realtime) return confirm ? undefined : heardLive(type, data);
  if (confirm || state === "listen") return;
  if (type === "computer.commands") {
    const step = data.steps.filter((s) => !isQuiet(s.line)).at(-1);
    if (step) run("busy", describe(step.line));
  } else if (type === "computer.label.updated" && data.label === "Thinking" && state === "run" && live !== "done") {
    if ($("status").dataset.text === "On it") run("busy", "Looking");
  } else if (ended && state === "run") {
    run("done", data.state === "done" ? "Done" : "Stopped");
    finish();
  }
});

/** In a live conversation the glass keeps the words, whoever says them. */
function heardLive(type, data) {
  if (type === "live.activity" && (data.interrupted || (data.who === "user" && data.active))) speaker.hush();
  if (type === "live.transcript" && data.text.trim()) words(data.text, false);
  if (type === "computer.commands") {
    const step = data.steps.filter((s) => !isQuiet(s.line)).at(-1);
    if (!step) return;
    const now = document.createElement("small");
    now.textContent = describe(step.line);
    $("words").replaceChildren(now);
    shape("listen", 520);
  }
}

document.fonts.ready.then(reshape);
