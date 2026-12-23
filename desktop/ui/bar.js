// The way in is the voice: it opens listening, at the foot of the screen, and
// shows the words. Whoever types instead gets a text box with their first key.
// The same surface says what Paraglide is doing and what it needs a yes for.
// Hands-free it stays, small, and everything goes by voice.
import { Spring, animator, clamp, swapText } from "./motion.js";
import { Mic, Speaker, chime } from "./speech.js";
import { Turn, meaning, own } from "./turns.js";
import { UNCONFIRMED, describe, isQuiet, order, question } from "./words.js";

const $ = (id) => document.getElementById(id);
const glass = $("glass");
document.body.className = eco.platform;
const FOOT = 22; // above the edge of the screen
const GLOBE = { ask: [14, 14, 32], run: [11, 11, 24], listen: [13, 13, 24], caption: [13, 13, 24], confirm: [14, 14, 32] };
const DOT = 6.5;
const DONE_STAYS_MS = 1800;
const READ_MS = 45; // a letter
const FIX_STAYS_MS = 20_000;
const CAPTION = 200; // letters: a longer answer gets a box to read it in
const REPLY_STAYS_MS = 14_000;
const ASKED_MS = 15 * 60_000; // the brain waits this long for an answer
const PROMPT = $("text").placeholder;
const DUCK_MS = 120; // somebody speaks over it for this long: it lowers its voice, and listens
const TAIL = 58; // of a long sentence, the end is what is being said now

const size = { w: new Spring(640), h: new Spring(60), show: new Spring(0, 0.18, 0.9), gx: new Spring(14), gy: new Spring(14), gs: new Spring(32) };
for (const k of ["w", "h", "gx", "gy", "gs"]) Object.assign(size[k], { response: 0.24, damping: 0.86 });
const level = new Spring(0, 0.12, 1);
const dots = [...$("mark").children];

let state = "ask";
let live = ""; // hear, busy, say, done
let shown = false;
let more = null; // hits, reply
let after = null; // what the caption gives way to, once it is said
let until = 0; // and read
let why = ""; // the last thing that went wrong in this task
let confirm = null;
let answered = false; // "yes" or "no" to what a panel's button asked, until it has run
let hits = [];
let chosen = 0;
let typing = 0;
let talking = false; // hands-free
let realtime = false; // the model itself hears and speaks
let hearing = null; // whose turn it is (turns.js), while it listens
let held = []; // sentences that wait until the user has finished theirs
let spoken = ""; // what is being said aloud, or just was
let speaking = 0;
let working = false; // a task is on
let adding = false; // and the user types something to it
let asked = null; // it asked something: { text, at }, until the user answers
let said = ""; // the last thing it said
let aloud = false; // the last request was spoken
let byItself = false; // nobody asked just now: it was time for it
let can = { mic: false, talk: false };
const timers = {};
const mic = new Mic();
const speaker = new Speaker();

// ---- drawing

const wake = animator((dt, now) => {
  const moving = Object.values(size).map((s) => s.step(dt)).some(Boolean);
  level.step(dt);
  const { w, h, show, gx, gy, gs } = size;
  glass.style.width = `${w.value}px`;
  glass.style.height = `${h.value}px`;
  glass.style.borderRadius = `${Math.min(h.value / 2, 28)}px`;
  glass.style.opacity = clamp(show.value);
  glass.style.transform = `translate(-50%, ${(1 - show.value) * 26 - FOOT}px) scale(${0.86 + 0.14 * show.value})`;
  for (const id of ["globe", "mark"]) $(id).style.transform = `translate(${gx.value}px, ${-gy.value}px) scale(${gs.value / 32})`;
  const alive = shown && state !== "ask";
  if (alive) {
    const t = now / 1000;
    dots.forEach((dot, i) => {
      const loud = live === "busy" ? 0 : clamp(level.value * [0.8, 1.15, 0.7][i] * (0.75 + 0.25 * Math.sin(t * 19 + i * 2.1)));
      const lift = live === "busy" ? Math.max(0, Math.sin(t * 7.5 - i * 0.85)) * -7 : 0;
      dot.style.height = `${DOT + loud * 22}px`;
      dot.style.translate = `0 ${lift}px`;
      dot.style.opacity = live === "hear" && !hearing?.spoke ? 0.72 + 0.28 * Math.sin(t * 2.4 - i * 0.7) : 1;
    });
  }
  if (confirm) countDown(now);
  if (moving) room();
  return moving || alive;
});

/** Where the glass is: only there does a click belong to it. */
let last = "";
function room() {
  const [w, h] = [size.w, size.h].map((s) => Math.round(Math.max(s.value, s.target)));
  const r = { x: Math.round((innerWidth - w) / 2), y: innerHeight - FOOT - h, width: w, height: h };
  if (last !== (last = JSON.stringify(r))) eco.send("room", r);
}

function shape(next, width) {
  if (next !== "caption") after = null;
  state = next;
  glass.dataset.state = next;
  glass.dataset.live = live;
  glass.style.setProperty("--w", `${width}px`);
  const head = document.querySelector(`[data-for=${next}]`).offsetHeight;
  $("more").style.bottom = `${head}px`;
  $("more").classList.toggle("on", Boolean(more));
  size.w.to(width);
  size.h.to(head + (more ? $("inner").offsetHeight : 0));
  const [x, y, wide] = GLOBE[next];
  size.gx.to(x), size.gs.to(wide), size.gy.to(head - y - wide); // from below: it grows upward
  glass.classList.toggle("alive", next !== "ask");
  glass.classList.toggle("free", talking);
  wake();
}

const reshape = () => shape(state, size.w.target);

/** The small one, with one line of words. `heard`: they are the user's own.
 * `short`: it ended before it was done, and gets no tick. */
function run(kind, text, { heard = false, short = false } = {}) {
  if (state === "caption" && kind !== "hear" && (speaking || performance.now() < until)) return void (after = { kind, text, short });
  live = kind;
  glass.classList.toggle("short", short);
  if (more?.kind === "hits") more = null; // what it said stays, under what it does
  glass.classList.toggle("words", heard);
  if (heard) {
    const tail = text.length > TAIL ? `…${text.slice(-TAIL).replace(/^\S*\s/, "")}` : text;
    $("status").dataset.text = tail;
    $("status").replaceChildren(Object.assign(document.createElement("span"), { textContent: tail }));
  } else swapText($("status"), text);
  const words = Math.min(420, $("status").lastElementChild.offsetWidth);
  const buttons = (kind !== "done" ? 0 : short ? 8 : 31) + (talking ? 42 : 0) + (kind === "busy" || (!talking && kind !== "done") ? 42 : 0);
  shape("run", Math.max(more ? 460 : 0, 48 + words + 10 + buttons));
}
/** As wide as its longest line: a box with wrapped text is as wide as it may be. */
function wide(line) {
  const r = document.createRange();
  r.selectNodeContents(line);
  return Math.ceil(Math.max(0, ...[...r.getClientRects()].map((x) => x.width)) / (0.86 + 0.14 * size.show.value)) + 1;
}

/** A sentence from Paraglide, the size of a sentence. It is not cut short by
 * news of what it does meanwhile. */
function caption(text) {
  after = null;
  more = null;
  live = working ? "busy" : "say";
  const line = $("caption").firstElementChild;
  line.textContent = text;
  until = performance.now() + 900 + text.length * READ_MS;
  clearTimeout(timers.caption);
  timers.caption = setTimeout(read, 900 + text.length * READ_MS + 10);
  shape("caption", 50 + wide(line) + (working ? 53 : 22));
}
function read() {
  if (state !== "caption" || speaking || performance.now() < until || !shown) return;
  if (talking) return working ? run("busy", after?.text ?? "On it") : waiting();
  if (!after && working) return run("busy", "On it");
  if (!after || (after.kind === "done" && !after.short)) return hide(); // no need to say that it is done
  run(after.kind, after.text, after);
  if (live === "done") finish();
}
const waiting = () => run("hear", "Listening");

function ask() {
  live = "";
  $("text").placeholder = adding ? "Add to it, or change it" : asked ? "Your answer" : PROMPT;
  shape("ask", 560);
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
    more = null;
    $("text").value = "";
    glass.classList.remove("typed");
    for (const [k, v] of [["w", 180], ["h", 50]]) size[k].jump(v);
    size.show.to(1);
  }
}

function open() {
  show();
  if (asked && performance.now() - asked.at > ASKED_MS) asked = null;
  if (asked) reply(asked.text);
  $("text").focus();
  if (can.mic) return listen(Boolean(asked));
  ask();
}

/** It needs an answer: the question stays, and the task waits for it. */
function asks() {
  working = adding = false;
  asked = { text: said, at: performance.now() };
  if (talking) return speaking ? undefined : waiting();
  chime(true);
  if (more?.kind !== "reply") reply(said);
  clearTimeout(timers.reply);
  if (aloud && can.mic && !byItself) return speaking ? undefined : listen(true); // speak() listens when it is said
  ask();
  $("text").focus();
  eco.send("asks"); // the keyboard, unless it is in use
}

/** Say something to the task that is on, while it waits. */
function add() {
  adding = true;
  more = null;
  $("text").focus();
  if (can.mic) return listen();
  ask();
}
function back(keep = false) {
  adding = false;
  if (!keep) {
    $("text").value = "";
    glass.classList.remove("typed");
  }
  eco.send("back");
  run("busy", $("status").dataset.text ?? "On it");
}

function hide() {
  if (!shown) return;
  shown = adding = working = false;
  quiet();
  clearTimeout(timers.reply);
  confirm = null;
  size.show.to(0);
  level.jump(0);
  wake();
  timers.hide = setTimeout(() => {
    more = null;
    eco.send("hidden");
  }, 130);
}

/** Stop listening and speaking; hands-free is over. */
function quiet() {
  if (realtime) eco.invoke("talk", false);
  if (talking) eco.send("free", false);
  talking = realtime = false;
  speaking = until = 0;
  spoken = "";
  hearing = null;
  release(false);
  level.to(0);
  mic.close();
  speaker.hush();
  eco.send("deafen");
}

/** Whatever is going on, not any more. */
function halt() {
  confirm = null; // stopping is its own answer
  asked = null;
  adding = false;
  eco.send("stop");
  working = false;
  if (talking && !realtime) {
    hush();
    more = null;
    return waiting();
  }
  quiet();
  eco.send("back");
  more = null;
  run("done", "Stopped", { short: true });
  finish();
}

/** The voice stops in the middle of a word. */
function hush() {
  until = 0;
  speaking = 0;
  spoken = "";
  speaker.hush();
}

function leave() {
  confirm = null;
  if (working) eco.send("stop");
  if (asked) eco.send("dismiss");
  asked = null;
  chime(false);
  quiet();
  hide();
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
  const found = text && !working && !asked ? await eco.invoke("search", text) : [];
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
  // Of Markdown, only what matters to the eye: headings, bullets and bold.
  let i = 0;
  for (const line of text.replace(/^(\s*)[-*] /gm, "$1• ").split(/(?<=\n)/)) {
    const [, heading, rest] = line.match(/^(#{1,4}\s+)?(.*)$/s);
    for (const [n, part] of rest.split("**").entries()) {
      box.append(...part.replaceAll("`", "").split(/(?<=\s)/).map((word) => {
        const s = document.createElement(heading || n % 2 ? "b" : "span");
        s.textContent = word;
        s.style.animationDelay = `${Math.min(i++ * 10, 400)}ms`;
        return s;
      }));
    }
  }
  const below = () => box.classList.toggle("more", box.scrollHeight - box.scrollTop - box.clientHeight > 8);
  box.addEventListener("scroll", below);
  $("inner").replaceChildren(box);
  requestAnimationFrame(below);
  if (fix) {
    const b = document.createElement("button");
    b.id = "fix";
    b.className = "button main";
    b.textContent = { permissions: "Fix permissions", model: "Set it up", speech: "Open Settings", dictation: "Open Settings", microphone: "Open Settings", pointer: "Use my pointer" }[fix];
    b.addEventListener("click", () => (fix === "pointer" ? submit("Yes, use my pointer.", false) : (eco.send("fix", fix === "microphone" ? "voice" : fix), hide())));
    $("inner").append(b);
  }
  more = { kind: "reply" };
  clearTimeout(timers.reply);
  if (!fix) timers.reply = setTimeout(() => state === "ask" && !asked && !working && !$("text").value && hide(), REPLY_STAYS_MS + text.length * 45);
}

/** The microphone was opened and nothing came of it: back to where it was. */
function unsaid(text, fix) {
  quiet();
  if (!working && text) return problem(text, fix);
  if (!working && !asked) return hide();
  if (!working) return reply(asked.text), ask();
  back();
  if (text) reply(text, fix), run("busy", $("status").dataset.text ?? "On it");
}

function problem(text, fix) {
  quiet();
  working = adding = false;
  confirm = null;
  more = null;
  if (text) reply(text, fix);
  if (!aloud) return ask();
  run("done", "That didn't work", { short: true });
  finish();
}

// ---- asking

async function submit(voice, spoke = voice !== undefined) {
  const hit = voice === undefined && more?.kind === "hits" ? hits[chosen] : null;
  const text = voice ?? $("text").value.trim();
  if (!text) return;
  typing++;
  byItself = false;
  if (hit && hit.kind !== "ask") {
    eco.invoke("open", hit.i);
    return hide();
  }
  $("text").value = "";
  glass.classList.remove("typed");
  more = null;
  aloud = spoke;
  hush();
  release(false);
  const joins = working;
  adding = false;
  asked = confirm = null; // words are no yes
  working = true;
  // The room talks too: until something comes of it, these are only words.
  if (talking) run("busy", text, { heard: true });
  else run("busy", joins ? "Got it" : "On it");
  const got = await eco.invoke("ask", { text, aloud });
  if (got.stopped || !shown) return;
  if (got.opened) {
    if (talking) chime(true);
    working = false;
    run("done", `Opened ${got.opened}`);
    return finish();
  }
  if ("problem" in got) {
    if (talking && !got.fix) return working = false, speak(got.problem);
    $("text").value = talking ? "" : text;
    glass.classList.toggle("typed", !talking);
    if (joins) return unsaid(got.problem, got.fix);
    problem(got.problem, got.fix);
  }
}

/** After a task: go on listening, or leave once it has been read and heard. */
function finish() {
  clearTimeout(timers.done);
  const reading = more?.kind === "reply" ? $("say").textContent.length * READ_MS + ($("fix") ? FIX_STAYS_MS : 0) : 0;
  timers.done = setTimeout(() => {
    if (!shown || live !== "done" || speaking || glass.matches(":hover")) return;
    if (talking) return waiting();
    hide();
  }, DONE_STAYS_MS + (talking ? 0 : reading));
}

function answer(approved) {
  if (!confirm) return;
  eco.send("confirm", { confirm_id: confirm.id, approved });
  confirm = null;
  answered = !working && (approved ? "yes" : "no");
  run("busy", approved ? "On it" : "Skipping that");
}

// ---- listening

function words(text, small) {
  $("words").classList.toggle("hint", small);
  const said = $("words").firstElementChild;
  said.textContent = text;
  if (state === "listen" || small) shape("listen", Math.max(more ? 460 : 0, 50 + wide(said) + (small ? 49 : 89)));
}

/** One thing said, then done. */
async function listen(answering = false) {
  show();
  hush();
  clearTimeout(timers.done);
  if (!answering) more = null;
  live = "";
  chime(true);
  words(adding ? "Listening. It waits for you" : "Listening, or just type", true);
  if (await attend()) await openMic();
}

/** Ready for the next sentence. False when nothing here can hear. */
async function attend() {
  const mine = (hearing = new Turn(talking));
  const trouble = await eco.invoke("listen");
  if (mine !== hearing) return false;
  if (trouble) unsaid(trouble.problem, trouble.fix);
  return !trouble;
}

async function openMic() {
  const works = await mic.open(hear);
  if (!works && shown) unsaid("EcoGPT can't use the microphone yet.", "microphone");
  return works;
}

function hear({ pcm, peak }) {
  const now = performance.now();
  if (!realtime && !hearing) return;
  eco.send("audio", pcm);
  if (!speaking) level.to(clamp(peak * 2.4));
  if (realtime) return;
  const what = hearing.hear(peak, now, speaking > 0);
  if (speaking) speaker.duck(hearing.over > DUCK_MS);
  if (working && talking && hearing.goesOn(now)) eco.send("draft", ""); // before there are words
  if (what === "over") heardAll();
  else if (what === "fresh") attend();
  else if (what === "nobody") unsaid();
  else if (what === "draft" && !working && !confirm && !speaking && meaning(hearing.text, spoken, false, true) === "words") eco.send("draft", hearing.text);
}

/** Its own words wait while the user is in the middle of a sentence. False:
 * what they said then made them pointless. */
const mayTalk = () => (talking && !realtime && hearing?.speaking ? new Promise((ok) => held.push(ok)) : true);
function release(yes) {
  for (const ok of held.splice(0)) ok(yes);
}

/** The sentence is over. Its words are there already; only without any does
 * the recognizer get to say its last. */
function heardAll() {
  if (!hearing) return;
  const { text, theirs } = hearing;
  hearing = null;
  if (!talking) mic.close();
  if (text) {
    eco.send("deafen");
    return heard(text, theirs);
  }
  eco.send("listened");
  if (talking) return void attend();
  more = null;
  run("busy", "Thinking");
}

/** A whole sentence from the user. */
function heard(text, theirs = hearing?.theirs) {
  if (!talking) return submit(text);
  attend();
  const means = meaning(text, theirs ? "" : spoken, false, !working && !confirm && !speaking);
  release(!means);
  if (!means) return;
  if (means === "leave") return leave();
  if (means === "stop") return halt();
  if (confirm && (means === "yes" || means === "no")) return answer(means === "yes");
  confirm = null; // neither: the task hears it, and does not take it for a yes
  hush();
  submit(text);
}

/** Hands-free: from here on it all goes by voice. */
async function talk() {
  if (talking) return leave();
  talking = true;
  confirm = null;
  more = null;
  show();
  glass.classList.remove("typed");
  waiting();
  eco.send("free", true);
  chime(true);
  const got = await eco.invoke("talk", true);
  if (!talking) return;
  if (got.problem) return problem(got.problem, got.fix);
  realtime = got.live;
  if (realtime || (await attend())) await openMic();
}

/** Aloud, with the words on screen while they are said. */
async function speak(text) {
  if (!(await mayTalk())) return;
  speaking++;
  spoken = `${spoken} ${text}`.slice(-600);
  if (text.length <= CAPTION) caption(text);
  else {
    reply(text);
    clearTimeout(timers.reply);
    run(working ? "busy" : "say", working ? $("status").dataset.text ?? "On it" : "Speaking");
  }
  let beat = 0.3;
  const pulse = setInterval(() => level.to(speaker.level === null ? beat * (0.4 + 0.6 * Math.random()) : clamp(speaker.level * 1.8)), 60);
  await speaker.say(text, () => (beat = 0.6));
  clearInterval(pulse);
  if (!speaking || --speaking) return;
  level.to(0);
  if (!shown) return;
  if (!talking) {
    if (asked) return reply(asked.text), byItself ? ask() : listen(true);
    return state === "caption" ? read() : working ? undefined : finish();
  }
  // What the room still carries of it is not the user.
  setTimeout(() => speaking || (spoken = ""), 1200);
  more = null;
  if (confirm) return;
  if (working) run("busy", $("status").dataset.text ?? "On it");
  else if (live !== "done") waiting();
}

// ---- the user

/** They type instead: the words they had said so far are theirs to finish. */
function typeInstead() {
  quiet();
  aloud = false;
  ask();
}
$("text").addEventListener("input", () => {
  if (state === "listen") typeInstead();
  suggest();
});
$("text").addEventListener("pointerdown", () => {
  clearTimeout(timers.reply);
  eco.send("focus");
});
document.querySelector("form").addEventListener("submit", (e) => (e.preventDefault(), submit()));
glass.addEventListener("pointerleave", () => live === "done" && finish());
$("mic").addEventListener("click", () => listen(Boolean(asked)));
$("talk").addEventListener("click", talk);
$("stop").addEventListener("click", halt);
$("enough").addEventListener("click", halt);
$("leave").addEventListener("click", leave);
$("cancel").addEventListener("click", () => unsaid());
$("send").addEventListener("click", heardAll);
$("yes").addEventListener("click", () => answer(true));
$("no").addEventListener("click", () => answer(false));
addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    if (confirm) answer(false);
    else if (talking) leave();
    else if (state === "run" || state === "caption") working ? halt() : hide();
    else if (working) state === "listen" ? unsaid() : back();
    else {
      if (asked) eco.send("dismiss");
      asked = null;
      hide();
    }
  }
  // Shift+Enter starts a new line, and an input method's own Enter is not ours.
  if (e.key === "Enter" && e.target === $("text") && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    submit();
  }
  if (more?.kind === "hits" && (e.key === "ArrowDown" || e.key === "ArrowUp")) {
    e.preventDefault();
    choose(chosen + (e.key === "ArrowDown" ? 1 : -1));
  }
});
// Clicking anywhere else puts it away, unless it has something to do or show.
addEventListener("blur", () => {
  if (adding && state === "ask") return back(true); // its Stop button again; the words are kept
  if (state === "ask" && !working && !asked && more?.kind !== "reply" && !speaking && shown) hide();
});

// ---- the engine

// The shortcut opens it, lets the user say something to the task that is on,
// or puts it away.
eco.on("toggle", () => {
  if (!shown) return open();
  if (talking) return leave();
  if (confirm) return;
  if (adding) return back();
  if ((state === "run" || state === "caption") && working) return add();
  if (state === "listen") return hearing?.spoke ? heardAll() : unsaid();
  if (state === "run" || state === "caption") return open(); // the next thing

  if (asked && document.activeElement !== $("text")) return $("text").focus();
  hide();
});
$("status").addEventListener("click", () => state === "run" && working && !talking && (eco.send("focus"), add()));
eco.on("due", async ({ text, say }) => {
  if (!shown) show();
  if (text) {
    submit(text, true);
    byItself = !talking;
    return;
  }
  await speak(say);
  if (shown && !talking && !working) (live = "done"), finish();
});
eco.on("forget", () => (asked = null));
eco.on("talk", talk);
eco.on("leave", () => shown && (talking ? leave() : hide()));
eco.on("setup", (it) => {
  can = it;
  $("mic").hidden = !can.mic;
  $("talk").hidden = !can.talk;
  $("talk").title = can.speak ? `Hands-free  ${can.speak}` : "Hands-free";
  Object.assign(speaker, { name: can.voice, rate: can.rate, cloud: can.cloud });
});
eco.on("piece", (piece) => speaker.piece(piece));
eco.on("heard", ({ text, final, settled, whole }) => {
  if (spoken) text = own(text, spoken);
  if (final) {
    if (!shown) return;
    if (text.trim()) return heard(text.trim());
    if (!talking) unsaid("Paraglide didn't catch that. Try again, or type it.");
    return;
  }
  if (!hearing || !text) return;
  if (text === hearing.text) return hearing.words(text, performance.now(), { whole, settled });
  if (speaking) {
    // Its own voice, or the user talking over it?
    if (!meaning(text, spoken, true, false, settled)) return;
    hush();
    hearing.theirs = true;
    more = null;
  }
  hearing.words(text, performance.now(), { whole, settled });
  if (!talking) return words(text, false);
  if (working) eco.send("draft", text); // nothing is sent off while they still speak
  if (order(text) === "stop" && (working || confirm)) return heardAll(); // at once
  if (!confirm) run("hear", text, { heard: true });
});
eco.on("deaf", ({ problem: why, fix }) => unsaid(why, fix));
eco.on("voice", (pcm) => {
  if (realtime) level.to(clamp(speaker.play(pcm) * 1.6));
});
eco.on("note", (text) => {
  why = text; // if the task ends on it
  if (!shown || confirm) return;
  if ((talking || aloud) && !realtime) return speak(text);
  reply(text);
  if (state === "run") run(live, $("status").dataset.text);
  else ask();
});
eco.on("off", () => {
  if (!shown) return;
  confirm = null;
  if (talking) waiting();
  else if (state === "run") ask();
});
// A written answer: it stays while there is something to read.
eco.on("answer", (text) => {
  if (!shown || !text) return;
  reply(text);
  if (confirm) return;
  if (state === "run") run(live, $("status").dataset.text);
  else ask();
});
eco.on("problem", ({ text, fix }) => {
  if (!shown) return;
  if (talking && fix === "pointer") return; // asked aloud: "yes" will do
  if (!talking || fix || realtime) return problem(text, fix);
  working = false; // said aloud, and it goes on listening
  speak(text);
});

const isOver = (d) => d.state === "done" || d.state === "stopped";
/** A button on a panel asked for something: here is what is done about it. */
eco.on("pressed", () => {
  show();
  if (state === "listen") quiet();
  clearTimeout(timers.done);
  working = true;
  more = null;
  run("busy", "On it");
});
eco.on("event", ({ type, data }) => {
  if (type === "confirm.request") show();
  if (!shown) return;
  if (type === "live.state" && !data.on && realtime) {
    // The realtime service turned it down: talk the ordinary way instead.
    realtime = false;
    return can.mic ? attend() : problem(`Speech isn't available right now. ${data.error ?? ""}`.trim());
  }
  if (type === "say") said = data.text;
  if (type === "say" && !realtime) {
    if (talking || (aloud && !adding)) return speak(data.text);
    if (working && !adding && data.text.length <= CAPTION) return caption(data.text);
    reply(data.text);
    return working && !adding ? run("busy", $("status").dataset.text ?? "On it") : ask();
  }
  if (type === "confirm.request") {
    adding = false;
    const length = data.countdown_s * 1000;
    confirm = { id: data.confirm_id, length, until: performance.now() + length };
    $("ask-what").textContent = question(data.summary);
    live = "";
    more = null;
    if (talking && !realtime) {
      spoken = $("ask-what").textContent;
      speaker.say(`${spoken}?`);
    }
    return shape("confirm", 460);
  }
  // Answered some other way, or the task ended under it: the question goes.
  const ended = type === "task.updated" && isOver(data);
  if (ended && data.aside && !realtime) {
    // Said to somebody else, or only half of it yet: as if nothing was.
    working = false;
    return talking ? speaking || confirm || waiting() : hide();
  }
  if (ended && data.waiting && !realtime) return (confirm = null), asks();
  if (ended) {
    working = adding = false;
    if (state === "caption") glass.dataset.live = live = "say"; // nothing left to stop
    if (data.state !== "done") until = 0;
  }
  if (type === "task.updated" && !ended) why = "";
  if (type === "task.updated" && data.state === "active" && talking && !realtime && !working) {
    working = true; // half a sentence, and nothing more came: it goes on with what it has
    if (!confirm && !speaking) run("busy", "On it");
  }
  if (confirm && (ended || (type === "computer.safety.finished" && data.withdrawn))) {
    confirm = null;
    run("busy", "Working");
  }
  if (answered && type === "sheet.update" && data.op === "pressed" && !working) {
    // A panel's button asked, and that is all there was to do.
    const no = answered === "no";
    answered = false;
    if (state !== "run") return;
    run("done", data.ok ? "Done" : no ? "Not sent or changed" : "That didn't work", { short: !data.ok });
    return finish();
  }
  if (realtime) return confirm ? undefined : heardLive(type, data);
  if (confirm || adding || state === "listen") return;
  if (type === "sheet.update" && working) {
    if (data.op === "find") run("busy", `Looking up ${data.title}`);
    if (data.op === "show") run("busy", "Drawing it");
  }
  if (type === "computer.commands") {
    const step = data.steps.filter((s) => !isQuiet(s.line)).at(-1);
    if (step && working) run("busy", describe(step.line)); // else it is a panel's button, which shows it itself
  } else if (type === "computer.label.updated" && data.label === "Thinking" && state === "run" && live !== "done") {
    if ($("status").dataset.text === "On it") run("busy", "Thinking");
  } else if (ended && (state === "run" || state === "caption")) {
    if (data.state !== "done" && why && !talking) reply(why);
    if (!speaking && data.state === "done") chime(true); // whoever handed it over may be looking elsewhere
    run("done", data.state === "done" ? "Done" : why === UNCONFIRMED ? "Please check" : why ? "Not finished" : "Stopped", { short: data.state !== "done" });
    finish();
  }
});

/** In a live conversation the line shows the words, whoever says them. */
function heardLive(type, data) {
  if (type === "live.activity" && (data.interrupted || (data.who === "user" && data.active))) speaker.hush();
  if (type === "live.transcript" && data.text.trim()) run(data.who === "user" ? "hear" : "say", data.text.trim(), { heard: true });
  if (type === "say") reply(data.text), run(live, $("status").dataset.text);
  if (type === "computer.commands") {
    const step = data.steps.filter((s) => !isQuiet(s.line)).at(-1);
    if (step) run("busy", describe(step.line));
  }
  if (type === "computer.label.updated" && data.label === "Listening" && live === "busy") waiting();
}

document.fonts.ready.then(reshape);
