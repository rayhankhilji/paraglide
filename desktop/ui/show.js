// What Paraglide does, playing on the first screen: someone asks, it goes to
// work, and the results come up over the horizon.
const ICONS = {
  calendar: ["#1a73e0", "M4.5 6.5h15v13h-15zM4.5 10.5h15M8.5 4v4M15.5 4v4"],
  chat: ["#0b7a43", "M4.5 5.5h15v11h-8l-4 3.5v-3.5h-3z"],
  receipt: ["#a35c00", "M6.5 4h11v16l-2.75-1.8L12 20l-2.75-1.8L6.5 20zM9.5 8.5h5M9.5 12h5"],
  table: ["#0b7a43", "M4.5 5.5h15v13h-15zM4.5 10h15M4.5 14.25h15M10.5 5.5v13"],
  mail: ["#1a73e0", "M4 6h16v12H4zM4.5 7l7.5 6 7.5-6"],
  sun: ["#a35c00", "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8ZM12 3v1.5M12 19.5V21M3 12h1.5M19.5 12H21M5.6 5.6l1.1 1.1M17.3 17.3l1.1 1.1M18.4 5.6l-1.1 1.1M6.7 17.3l-1.1 1.1"],
  map: ["#1a73e0", "M12 20.5s6.5-5.6 6.5-10.7a6.5 6.5 0 1 0-13 0c0 5.1 6.5 10.7 6.5 10.7ZM12 7.5a2.3 2.3 0 1 0 0 4.6 2.3 2.3 0 0 0 0-4.6Z"],
};
const SCENES = [
  ["Move lunch with Sam to Friday", "Lunch is moved", [["calendar", "Opening Calendar", "Lunch with Sam", "Friday, 13:00"], ["chat", "Writing to Sam", "Friday works better", "Sent to Sam"]]],
  ["Plan Saturday's tree planting", "Saturday is planned", [["sun", "Checking the weather", "Sunny, 19°", "Saturday morning"], ["map", "Finding a place", "North Gate", "Meet at 9:30"], ["mail", "Writing invites", "12 invites", "Sent"]]],
  ["File this receipt for me", "Receipt is filed", [["receipt", "Reading the receipt", "€48.2", "Train to Lyon"], ["table", "Filling in expenses", "December expenses", "One row added"]]],
];
const KEY_MS = 26;
const $ = (id) => document.getElementById(id);
const wait = (ms) => new Promise((ok) => setTimeout(ok, ms));

function card([icon, , title, note]) {
  const [color, path] = ICONS[icon];
  const el = document.createElement("div");
  el.className = "card";
  el.innerHTML = `<svg viewBox="0 0 24 24" style="--c:${color}"><path d="${path}"/></svg><div><b></b><small></small></div>`;
  el.querySelector("b").textContent = title;
  el.querySelector("small").textContent = note;
  return el;
}

function say(text, run) {
  $("said").textContent = text;
  const words = $("said").offsetWidth;
  if (run) $("pane").style.width = `${46 + words + run}px`;
  else $("caret").style.left = `${62 + words}px`;
}

/** Plays until `going()` is false. */
export async function show(glider, going) {
  for (let i = 0; going(); i = (i + 1) % SCENES.length) {
    const [ask, end, steps] = SCENES[i];
    $("pane").className = "";
    $("pane").style.width = "480px";
    say("");
    $("cards").replaceChildren();
    $("cards").style.opacity = 1;
    await wait(500);
    for (let n = 1; n <= ask.length && going(); n++) {
      say(ask.slice(0, n));
      await wait(KEY_MS);
    }
    await wait(320);
    $("pane").classList.add("run");
    for (const step of steps) {
      if (!going()) return;
      say(step[1], 22);
      const el = card(step);
      $("cards").append(el);
      await wait(240);
      const box = el.getBoundingClientRect();
      await glider.fly({ x: box.x + box.width * 0.72, y: box.y + box.height * 0.6 });
      glider.click();
      el.classList.add("hit");
      await wait(120);
      el.classList.remove("hit");
      await wait(420);
    }
    if (!going()) return;
    say(end, 52);
    $("pane").classList.add("done");
    await wait(2300);
    $("cards").style.opacity = 0;
    await wait(200);
  }
}
