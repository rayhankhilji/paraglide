import { voices } from "./speech.js";

const $ = (id) => document.getElementById(id);
const all = (q) => [...document.querySelectorAll(q)];
document.body.className = eco.platform;

// ---- the title bar

eco.on("place", ({ back, forward }) => {
  $("back").disabled = !back;
  $("forward").disabled = !forward;
});
eco.on("colors", ({ side }) => {
  // The page can be dark while the system is light.
  const [r, g, b] = side.match(/\d+/g).map(Number);
  document.documentElement.style.colorScheme = r * 0.3 + g * 0.6 + b * 0.1 < 128 ? "dark" : "light";
  document.documentElement.style.setProperty("--side", side);
});
let online = true;
eco.on("online", (yes) => {
  online = yes;
  $("offline-title").textContent = navigator.onLine ? "EcoGPT can't be reached" : "You're offline";
  $("offline-note").textContent = navigator.onLine ? "Your connection works, but ecogpt.com didn't answer. Try again in a moment." : "EcoGPT opens by itself when you're back.";
  $("retry").disabled = false;
  $("offline").hidden = yes || !$("settings").hidden;
});
const leave = (to) => (open(false), eco.send("go", to));
$("back").addEventListener("click", () => leave("back"));
$("forward").addEventListener("click", () => leave("forward"));
const retry = () => {
  $("retry").disabled = true; // until the page has loaded, or has failed again
  eco.send("retry");
};
$("retry").addEventListener("click", retry);
addEventListener("online", () => online || retry());
$("paraglide").addEventListener("click", () => eco.send("paraglide"));

// ---- settings

function open(yes) {
  if ($("settings").hidden === !yes) return;
  $("settings").hidden = !yes;
  $("offline").hidden = yes || online;
  $("gear").ariaExpanded = yes;
  eco.send("view", yes);
  if (yes) refresh();
}
$("gear").addEventListener("click", () => open($("settings").hidden));
eco.on("settings", () => open(true));
addEventListener("keydown", (e) => e.key === "Escape" && !recording && open(false));
addEventListener("focus", () => $("settings").hidden || refresh());

const NOTES = {
  speed: { fast: "The cheapest model. A little quicker, and it makes more mistakes.", balanced: "Makes fewer mistakes than Fast. A little slower, and it costs more.", smart: "The strongest model, for hard tasks. Slowest, and costs the most." },
  ask: { risky: "It asks before it sends, buys, or deletes something.", never: "It sends, buys and deletes without asking. It still asks before it closes or quits something." },
  speech: { cloud: "Quicker, spells names right, and sounds like a person. While it listens, what the microphone hears goes to OpenRouter's speech services.", here: "Your voice stays on this Mac. It mishears more, and sounds like a computer." },
  where: { pointer: "It moves your pointer. Move the mouse to take it back.", background: "You keep your pointer and go on working. Some apps ignore clicks they get this way." },
};
let now;

function slide(pick) {
  const on = pick.querySelector("[aria-checked=true]");
  pick.style.setProperty("--x", `${on?.offsetLeft ?? 0}px`);
  pick.style.setProperty("--w", `${on?.offsetWidth ?? 0}px`);
}
function choose(pick, value) {
  for (const b of pick.children) {
    b.role = "radio";
    b.ariaChecked = b.dataset.is === value;
    b.tabIndex = b.dataset.is === value ? 0 : -1;
  }
  slide(pick);
}
/** "⌃⇧Space" as keys. */
const keysOf = (name) => (name ?? "").split(/\s|(?<=[⌃⌥⇧⌘])/).filter(Boolean);

async function refresh() {
  now = await eco.invoke("settings");
  for (const p of all("[data-set]")) {
    const name = p.dataset.set;
    choose(p, now[name]);
    $(`${name}-note`).textContent = NOTES[name][now[name]];
  }
  for (const s of all("[data-switch]")) s.ariaChecked = now[s.dataset.switch];
  for (const k of all(".keys")) if (k !== recording) showKeys(k);
  $("rate").value = now.rate;
  if (document.activeElement !== $("about")) $("about").value = now.about;
  fillVoices();
  $("company").replaceChildren(...Object.entries(now.models).map(([id, m]) => Object.assign(document.createElement("button"), { type: "button", textContent: m.name })));
  Object.keys(now.models).forEach((id, i) => ($("company").children[i].dataset.is = id));
  company(picked ?? now.model ?? "anthropic");
  for (const el of [$("may"), $("may-title")]) el.hidden = !now.may;
  for (const s of all("[data-may]")) may(s, now.may?.[s.dataset.may]);
  $("speech-row").hidden = !now.canCloud;
  $("talk-now").disabled = !now.mac;
  $("talk-note").textContent = now.mac ? 'It listens until you say "goodbye". Say "stop" to interrupt.' : "Only on a Mac for now.";
  $("voice-note").textContent = `What it answers with.${now.mac && !now.cloud ? " Your Mac has more under Accessibility, Spoken Content." : ""}`;
}
document.fonts.ready.then(() => all(".pick").forEach(slide));
new ResizeObserver(() => all(".pick").forEach(slide)).observe($("column"));

function may(el, yes) {
  el.classList.toggle("on", Boolean(yes));
  if (yes) return el.replaceChildren("On");
  const b = Object.assign(document.createElement("button"), { className: "button main", textContent: "Turn on" });
  b.addEventListener("click", () => eco.send("again-from", "permissions"));
  el.replaceChildren(b);
}

/** Shows the change at once, and takes it back if it can't be. */
async function set(name, value) {
  now[name] = value;
  return eco.invoke("set", { name, value });
}
for (const p of all("[data-set]")) {
  const name = p.dataset.set;
  p.addEventListener("click", async ({ target }) => {
    const value = target.dataset.is;
    if (!value || value === now[name]) return;
    choose(p, value);
    $(`${name}-note`).textContent = NOTES[name][value];
    p.classList.add("wait");
    const problem = await set(name, value);
    p.classList.remove("wait");
    await refresh();
    if (problem) $(`${name}-note`).textContent = problem;
  });
}
// Arrow keys move along a row of choices.
addEventListener("keydown", (e) => {
  const way = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
  const to = way && e.target.role === "radio" && e.target[way > 0 ? "nextElementSibling" : "previousElementSibling"];
  if (to) to.focus(), to.click();
});
for (const s of all("[data-switch]")) {
  s.addEventListener("click", () => {
    s.ariaChecked = !now[s.dataset.switch];
    set(s.dataset.switch, !now[s.dataset.switch]);
  });
}

// ---- voice

function fillVoices() {
  const here = voices();
  const online = Object.entries(now?.cloud ?? {});
  $("voice-row").hidden = !here.length && !online.length;
  const list = here.map((v) => new Option(v.name));
  $("voice").replaceChildren(...(online.length
    ? [...online.map(([id, name]) => new Option(name, id)), ...(list.length ? [Object.assign(document.createElement("optgroup"), { label: "On this Mac" })] : [])]
    : [new Option("Best on this computer", ""), ...list]));
  $("voice").querySelector("optgroup")?.append(...list);
  $("voice").value = now?.voice ?? "";
  if ($("voice").selectedIndex < 0) $("voice").selectedIndex = 0;
}
speechSynthesis.addEventListener("voiceschanged", () => now && fillVoices());
const SAMPLE = "Done. Your summary is in Notes.";
let sound;
async function sample() {
  speechSynthesis.cancel();
  sound?.close();
  sound = null;
  if (Object.hasOwn(now.cloud ?? {}, $("voice").value)) {
    const pcm = await eco.invoke("sample", SAMPLE);
    if (pcm) {
      const ints = new Int16Array(pcm.buffer.slice(pcm.byteOffset, pcm.byteOffset + (pcm.byteLength & ~1)));
      sound = new AudioContext({ sampleRate: 24000 });
      const b = sound.createBuffer(1, ints.length, 24000);
      b.copyToChannel(Float32Array.from(ints, (v) => v / 32768), 0);
      const from = sound.createBufferSource();
      from.buffer = b;
      from.connect(sound.destination);
      from.start();
      return;
    }
  }
  const u = new SpeechSynthesisUtterance(SAMPLE);
  u.voice = voices().find((v) => v.name === $("voice").value) ?? voices()[0] ?? null;
  u.rate = Number($("rate").value);
  speechSynthesis.speak(u);
}
$("hear").addEventListener("click", sample);
$("voice").addEventListener("change", () => set("voice", $("voice").value).then(sample));
$("rate").addEventListener("change", () => set("rate", Number($("rate").value)).then(sample));
$("talk-now").addEventListener("click", () => eco.send("talk-now"));
$("about").addEventListener("change", () => set("about", $("about").value.trim()));

// ---- shortcuts

let recording = null;
const showKeys = (el) => el.replaceChildren(...keysOf(now.shortcuts[el.dataset.which]).map((k) => Object.assign(document.createElement("kbd"), { textContent: k })));
function stopRecording() {
  if (!recording) return;
  const el = recording;
  recording = null;
  el.classList.remove("now");
  eco.send("recording", false);
  showKeys(el);
}
for (const el of all(".keys")) {
  el.addEventListener("click", () => {
    if (recording) return stopRecording();
    recording = el;
    $("keys-wrong").textContent = "";
    el.classList.add("now");
    el.textContent = "Press the keys";
    eco.send("recording", true);
  });
  el.addEventListener("blur", () => recording === el && stopRecording());
  el.addEventListener("keydown", async (e) => {
    if (recording !== el) return;
    e.preventDefault();
    if (e.key === "Escape") return e.stopPropagation(), stopRecording(); // or it closes the settings too
    const key = e.code === "Space" ? "Space" : e.code.match(/^(?:Key|Digit)(.)$/)?.[1] ?? e.code.match(/^F\d+$/)?.[0];
    if (!key) return;
    const held = [["Control", e.ctrlKey], ["Alt", e.altKey], [now.mac ? "Command" : "Super", e.metaKey], ["Shift", e.shiftKey]].filter(([, on]) => on).map(([k]) => k);
    const problem = await eco.invoke("shortcut", { which: el.dataset.which, keys: [...held, key].join("+") });
    now = await eco.invoke("settings");
    stopRecording();
    $("keys-wrong").textContent = problem ?? "";
  });
}

// ---- the model

let picked = null;
function company(id) {
  const m = now.models[id];
  choose($("company"), id);
  $("key").hidden = id === "demo";
  $("get-key").hidden = m.key;
  $("key").firstElementChild.placeholder = m.key ? "Key saved. Paste a new one to change it" : `Paste your ${m.name} key, ${m.hint}`;
  $("uses").textContent = id === "demo" ? "A practice run. It never clicks." : id === now.model ? `Now ${now.uses}` : "Pictures of your screen go there while Paraglide works.";
}
async function save() {
  if ($("save-key").disabled) return; // Enter again, while it is being checked
  const input = $("key").firstElementChild;
  $("save-key").disabled = true;
  $("key-wrong").textContent = "";
  const problem = await eco.invoke("model", { model: picked ?? now.model ?? "anthropic", key: input.value });
  $("save-key").disabled = false;
  if (problem) return ($("key-wrong").textContent = problem), input.focus();
  input.value = "";
  picked = null;
  refresh();
}
$("company").addEventListener("click", ({ target }) => {
  if (!target.dataset.is) return;
  picked = target.dataset.is;
  $("key-wrong").textContent = "";
  company(picked);
  if (now.models[picked].key) save();
  else $("key").firstElementChild.focus();
});
$("key").addEventListener("submit", (e) => (e.preventDefault(), save()));
$("get-key").addEventListener("click", () => eco.send("page", picked ?? now.model ?? "anthropic"));
