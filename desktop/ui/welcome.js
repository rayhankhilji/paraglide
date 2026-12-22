// The first run: from night to day over the Earth, with Paraglide's own cursor
// leading the way.
import { Glider } from "./glider.js";
import { skyLight } from "./horizon.js";
import { Spring, animator, reduced } from "./motion.js";
import { show } from "./show.js";

const $ = (id) => document.getElementById(id);
const facts = await eco.invoke("facts");
const steps = ["hello", "model", ...(facts.acts || (await eco.invoke("permissions")) ? ["permissions"] : []), "ready"];
const DAWN = { hello: 0.13, model: 0.36, permissions: 0.52, ready: 1 };
let step;
let model = facts.model ?? "anthropic";

for (const h of document.querySelectorAll("h1")) {
  h.setAttribute("aria-label", h.textContent);
  h.replaceChildren(...h.textContent.split(/(?<=\s)/).map((w, i) => {
    const s = document.createElement("span");
    s.textContent = w;
    s.style.setProperty("--i", i);
    return s;
  }));
}

// ---- the sky

const light = skyLight($("sky"));
document.body.classList.toggle("flat", !light.gl); // the photos themselves, then
const picture = async (src) => {
  const img = new Image();
  img.src = src;
  await img.decode();
  return img;
};
(await Promise.all(["night", "day"].map((n) => picture(`assets/earth-${n}.webp`)))).forEach((img, i) => light.image(["night", "day"][i], i, img));
const dawn = new Spring(0, 2.1, 1);
const warp = new Spring(1, 1.5, 1);
const mouse = { x: new Spring(0, 0.9, 1), y: new Spring(0, 0.9, 1) };
const sky = animator((dt, now) => {
  for (const s of [dawn, warp, mouse.x, mouse.y]) s.step(dt);
  light.draw(innerWidth, innerHeight, { t: now / 1000, dawn: dawn.value, rise: dawn.value, warp: warp.value, mx: mouse.x.value, my: mouse.y.value });
  return (light.gl && !reduced.matches) || dawn.value !== dawn.target;
});
sky();
addEventListener("mousemove", (e) => {
  mouse.x.to((e.clientX / innerWidth) * 2 - 1);
  mouse.y.to(1 - (e.clientY / innerHeight) * 2);
});

// ---- the cursor that shows the way

const glider = new Glider($("glider"), { size: 1.25, trail: 110 });
const spot = (el, x = 0.5, y = 0.5) => {
  const b = el.getBoundingClientRect();
  return { x: b.x + b.width * x, y: b.y + b.height * y };
};
const wait = (ms) => new Promise((ok) => setTimeout(ok, ms));

async function lead() {
  const mine = step;
  if (mine === "hello") {
    glider.place({ x: -60, y: 420 });
    await wait(150);
    await glider.fly({ x: innerWidth * 0.8, y: 196 }, { length: 850, bend: 0.2 });
    await show(glider, () => step === "hello");
    return;
  }
  await wait(240);
  if (mine !== step) return;
  if (mine === "model") glider.fly(spot(document.querySelector("#models [aria-checked=true]"), 0.84, 0.72), { length: 320, bend: 0.16 });
  if (mine === "permissions") point(320);
  if (mine === "ready") {
    await glider.fly(spot($("keys").lastElementChild ?? $("finish"), 0.86, 0.62), { length: 420, bend: 0.2 });
    glider.click();
  }
}

// ---- moving on

function go(to) {
  if (to === step) return;
  const first = !step;
  if (to !== "permissions") guide(null);
  step = to;
  document.body.style.setProperty("--wait", first ? "420ms" : "60ms");
  for (const id of steps) {
    $(id).classList.toggle("on", id === to);
    $(id).inert = id !== to;
  }
  document.body.classList.toggle("day", to === "ready");
  dawn.to(DAWN[to]);
  if (!first) warp.velocity = 2.6;
  warp.to(0);
  sky(); // with reduced motion it stands still, and has to be drawn again
  eco.send("at", to);
  if (to === "permissions") look();
  lead();
}
const next = () => go(steps[steps.indexOf(step) + 1]);

// ---- the model

const NOTES = { anthropic: "Claude, with your key", openai: "Adds live conversation", openrouter: "Uses your credits", demo: "No key, just a look" };
for (const [id, m] of Object.entries(facts.models)) {
  const b = document.createElement("button");
  b.role = "radio";
  b.dataset.id = id;
  const name = document.createElement("b");
  const note = document.createElement("small");
  name.textContent = m.name;
  note.textContent = id !== "demo" && m.key ? "Key saved" : NOTES[id];
  b.append(name, note);
  b.addEventListener("click", () => {
    pick(id);
    glider.fly(spot(b, 0.84, 0.72)).then(() => glider.click());
    if (id !== "demo") $("key").firstElementChild.focus();
  });
  $("models").append(b);
}

function pick(id) {
  model = id;
  const { name, key, hint } = facts.models[id];
  for (const b of $("models").children) b.ariaChecked = b.dataset.id === id;
  $("key").classList.toggle("off", id === "demo");
  $("key").inert = id === "demo";
  $("key").firstElementChild.value = "";
  $("key").firstElementChild.placeholder = key ? "Saved. Paste a new key to change it" : `Paste your ${name} key, ${hint}`;
  $("terms").textContent = id === "demo"
    ? "The demo plays a practice run. It never clicks, and nothing leaves this computer."
    : `While Paraglide works, pictures of your screen and what you ask go to ${name}, on your own account there. Nothing is sent when it isn't working.`;
  $("agree").textContent = id === "demo" ? "Continue" : "Agree and continue";
  wrong("");
}
function wrong(text) {
  $("problem").textContent = text;
  $("key").classList.remove("wrong");
  void $("key").offsetWidth;
  $("key").classList.toggle("wrong", Boolean(text));
}
pick(model);

async function agree() {
  if ($("agree").disabled) return; // Enter again, while it is being checked
  const chosen = model;
  const input = $("key").firstElementChild;
  const label = $("agree").textContent;
  $("agree").disabled = true;
  if (input.value) $("agree").textContent = "Checking the key…";
  const problem = await eco.invoke("model", { model: chosen, key: input.value });
  $("agree").disabled = false;
  $("agree").textContent = label;
  if (step !== "model") return; // "Set up later" meanwhile
  if (problem) return wrong(problem), input.focus();
  facts.models[chosen].key = true;
  input.value = "";
  Object.assign(facts, await eco.invoke("facts"));
  tellHow();
  next();
}
$("key").addEventListener("submit", (e) => (e.preventDefault(), agree()));
$("key").firstElementChild.addEventListener("input", () => $("problem").textContent && wrong(""));
$("agree").addEventListener("click", agree);
$("page").addEventListener("click", () => eco.send("page", model));

// ---- permissions

const rows = [...$("grants").children];
const LISTS = { screen: "Screen Recording", control: "Accessibility" };
let guiding = null;
let proved = false; // a real nudge of the pointer arrived

for (const li of rows) {
  const give = document.createElement("div");
  give.className = "give";
  give.innerHTML = '<button class="button">Allow</button><svg viewBox="0 0 24 24"><path pathLength="1" d="m6 12.5 4 4 8-9"/></svg>';
  give.firstChild.addEventListener("click", () => {
    const { what } = li.dataset;
    if (LISTS[what] && !facts.loose) guide(what);
    eco.invoke("grant", what);
  });
  li.append(give);
}

/** Makes the window a small card beside System Settings, or whole again. */
function guide(what) {
  if (what === guiding) return;
  guiding = what;
  document.body.classList.toggle("small", Boolean(what));
  if (what) say(`In System Settings, turn on EcoGPT under ${LISTS[what]}.`);
  eco.send("small", Boolean(what));
}
const say = (text) => ($("how-to").textContent = text);
$("settings").addEventListener("click", () => eco.send("pane", guiding));
$("again").addEventListener("click", async () => {
  await eco.invoke("again", guiding);
  say("Cleared. Now turn EcoGPT on once more.");
});
$("back").addEventListener("click", () => guide(null));
$("tile").addEventListener("dragstart", (e) => {
  e.preventDefault();
  eco.send("drag");
});

const point = (length) => {
  const li = rows.find((r) => r.classList.contains("now"));
  return glider.fly(li ? spot(li.lastElementChild, 0.8, 0.7) : spot($("allowed"), 0.86, 0.6), length && { length, bend: 0.16 });
};

// The window grows back over a few frames: aim again once it has.
let settling;
addEventListener("resize", () => {
  clearTimeout(settling);
  settling = setTimeout(() => step === "permissions" && !guiding && point(), 120);
});

let looking = false;
async function look() {
  if (looking) return;
  looking = true;
  while (step === "permissions") {
    const has = (await eco.invoke("permissions")) ?? {};
    if (has.control && !proved) {
      proved = Boolean((await eco.invoke("permissions", true))?.control);
      has.control = proved;
      if (!proved && guiding !== "screen") {
        guide("control");
        say("EcoGPT is on, but your Mac still blocks its clicks. Clear the old switch below, then turn it on again.");
      }
    }
    if (step !== "permissions") break;
    const fresh = rows.filter((li) => has[li.dataset.what] && !li.classList.contains("given"));
    if (guiding && has[guiding]) {
      guide(null);
      await wait(350);
    }
    for (const li of rows) {
      const given = Boolean(has[li.dataset.what]);
      li.querySelector("button").inert = given;
      li.classList.toggle("given", given);
      li.classList.toggle("now", li === rows.find((r) => !has[r.dataset.what]));
    }
    const enough = has.screen && has.control;
    $("allowed").disabled = !enough;
    document.querySelector("#permissions [data-skip]").hidden = enough;
    if (fresh.length) {
      warp.velocity = 1;
      point().then(() => glider.click());
    }
    await wait(900);
  }
  looking = false;
}
$("loose").hidden = !facts.loose;

// ---- ready

function tellHow() {
  $("how").textContent = (facts.shortcut ? "Press this from any app, then type what you want." : "Another app uses the shortcut. Open Paraglide from the EcoGPT window instead.")
    + (facts.acts ? "" : " For now it only shows what it would do.");
}
// Keys as they are printed on this keyboard, by what the browser calls them.
const mac = eco.platform === "darwin";
const PRINTED = { "⌃": ["control", "⌃", "Control"], "⌥": ["option", "⌥", "Alt"], "⇧": ["shift", "⇧", "Shift"], "⌘": ["command", "⌘", "Meta"], Ctrl: ["Ctrl", "", "Control"], Alt: ["Alt", "", "Alt"], Shift: ["Shift", "", "Shift"], Space: ["space", "", " "] };
const caps = new Map();
for (const k of (facts.shortcut ?? "").split(/\s|(?<=[⌃⌥⇧⌘])/).filter(Boolean)) {
  const [name, sign, key] = PRINTED[k] ?? [k, "", k.toLowerCase()];
  const cap = document.createElement("button");
  cap.className = `cap${k === "Space" ? " wide" : ""}`;
  cap.ariaLabel = name;
  cap.innerHTML = "<span><i></i><em></em></span>";
  cap.querySelector("i").textContent = mac ? sign : "";
  cap.querySelector("em").textContent = name;
  $("keys").append(cap);
  caps.set(key, cap);
}
$("keys").classList.add("hint");
const press = (cap, yes) => {
  $("keys").classList.remove("hint");
  cap?.classList.toggle("down", yes);
};
addEventListener("keydown", (e) => step === "ready" && caps.has(e.key) && press(caps.get(e.key), true));
addEventListener("keyup", (e) => press(caps.get(e.key), false));
addEventListener("blur", () => caps.forEach((cap) => cap.classList.remove("down")));
$("keys").addEventListener("click", () => {
  for (const cap of caps.values()) press(cap, true);
  setTimeout(() => {
    for (const cap of caps.values()) press(cap, false);
    eco.send("try");
  }, 170);
});
const talkHow = facts.voice && facts.talk ? "Try it now. Add Shift and it's hands-free: just talk." : "Try it now.";
$("talk-keys").textContent = facts.shortcut ? talkHow : "";
$("finish").addEventListener("click", () => eco.send("finish"));
tellHow();
// They pressed it: the keys and the sky answer.
eco.on("tried", async (how) => {
  if (step !== "ready") return;
  for (const cap of caps.values()) press(cap, true);
  warp.velocity = 2;
  $("talk-keys").className = "yes";
  $("talk-keys").textContent = how === "talk" ? "Hands-free. Say something." : "That's it. Ask for anything, or press it again to close.";
  await wait(220);
  for (const cap of caps.values()) press(cap, false);
});

for (const b of document.querySelectorAll("[data-next]")) b.addEventListener("click", next);
for (const b of document.querySelectorAll("[data-skip]")) b.addEventListener("click", () => go("ready"));
eco.on("step", (to) => steps.includes(to) && go(to));
await document.fonts.ready;
go(steps.includes(location.hash.slice(1)) ? location.hash.slice(1) : "hello");
