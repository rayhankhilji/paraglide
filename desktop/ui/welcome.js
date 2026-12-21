import { reduced } from "./motion.js";
import { Film, LENGTH } from "./film.js";

const $ = (id) => document.getElementById(id);
const facts = await eco.invoke("facts");
const steps = ["hello", "model", ...(facts.permissions ? ["permissions"] : []), "try"];
let step;
let model = facts.model ?? "openai";

function go(to) {
  step = to;
  for (const id of steps) {
    $(id).classList.toggle("on", id === to);
    $(id).classList.toggle("past", steps.indexOf(id) < steps.indexOf(to));
  }
  if (to === "hello") play();
}
const next = () => go(steps[steps.indexOf(step) + 1]);

// ---- hello

const film = new Film($("film"));
function play() {
  if (reduced.matches) return film.draw(8300);
  let start;
  const frame = (now) => {
    if (step !== "hello") return;
    start ??= now;
    film.draw((now - start) % LENGTH);
    requestAnimationFrame(frame);
  };
  requestAnimationFrame(frame);
}

// ---- model

for (const [id, m] of Object.entries(facts.models)) {
  const b = document.createElement("button");
  b.role = "radio";
  b.dataset.id = id;
  const name = document.createElement("b");
  const note = document.createElement("small");
  name.textContent = m.name;
  note.textContent = id === "demo" ? "No key, just a look" : m.key ? "Key saved" : "Your key";
  b.append(name, note);
  b.addEventListener("click", () => pick(id));
  $("models").append(b);
}

function pick(id) {
  model = id;
  $("key").lastElementChild.value = "";
  const { name, key, voice } = facts.models[id];
  for (const b of $("models").children) b.ariaChecked = b.dataset.id === id;
  $("key").classList.toggle("off", id === "demo");
  $("key").inert = id === "demo";
  $("key").firstElementChild.textContent = `${name} key`;
  $("key").lastElementChild.placeholder = key ? "Saved. Paste a new one to change it" : "Paste your key";
  $("terms").textContent = id === "demo"
    ? "Demo plays a scripted practice run. It never clicks, and nothing leaves this computer."
    : `While Paraglide works on something, pictures of your screen and what you ask${voice ? ", typed or spoken," : ""} go to ${name}. Nothing is sent when it isn't working.`;
  $("agree").textContent = id === "demo" ? "Continue" : "Agree and continue";
  document.querySelector(".problem").textContent = "";
}
pick(model);

$("agree").addEventListener("click", async () => {
  const input = $("key").lastElementChild;
  const problem = await eco.invoke("model", { model, key: input.value });
  document.querySelector(".problem").textContent = problem ?? "";
  if (problem) return input.focus();
  input.value = "";
  next();
});

// ---- permissions

async function showGrants() {
  const { permissions } = await eco.invoke("facts");
  for (const li of $("grants").children) {
    const on = permissions[li.dataset.what];
    li.classList.toggle("on", on);
    li.querySelector("button").textContent = on ? "Allowed" : "Allow";
  }
}
if (facts.permissions) {
  for (const li of $("grants").children) li.querySelector("button").addEventListener("click", () => eco.invoke("grant", li.dataset.what).then(showGrants));
  setInterval(() => step === "permissions" && showGrants(), 1000);
  showGrants();
}

// ---- try

for (const k of (facts.shortcut ?? "Ctrl Space").replace("⌃", "⌃ ").replace("⇧", "⇧ ").split(" ").filter(Boolean)) $("keys").append(Object.assign(document.createElement("kbd"), { textContent: k }));
$("keys").hidden = !facts.shortcut;
$("how").textContent = (facts.shortcut ? "Press it from any app, then type or talk." : "Another app has the shortcut. Open Paraglide from the EcoGPT window instead.")
  + (facts.acts ? " Press Escape twice to stop everything." : " On this system it shows what it would do and doesn't click yet.");
$("open").addEventListener("click", () => eco.send("try"));
$("finish").addEventListener("click", () => eco.send("finish"));

for (const b of document.querySelectorAll("[data-next]")) b.addEventListener("click", next);
document.querySelector("[data-skip]").addEventListener("click", () => go("try"));
go(steps.includes(location.hash.slice(1)) ? location.hash.slice(1) : "hello");
