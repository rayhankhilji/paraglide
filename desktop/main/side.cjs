// Runs beside EcoGPT's page, out of its reach: tells the window which
// colours the page has, so the title bar can carry them on. Reads nothing else.
const { ipcRenderer } = require("electron");

const LOOK_MS = 400;
const solid = (el) => /^rgb\(/.test(getComputedStyle(el).backgroundColor);
const colorOf = (el) => getComputedStyle(el).backgroundColor;

/** The panel along the left edge, as tall as the page. */
function sidebar() {
  let found = null;
  for (let el = document.elementFromPoint(1, innerHeight / 2); el && el !== document.body; el = el.parentElement) {
    const { height, width } = el.getBoundingClientRect();
    if (height >= innerHeight * 0.9 && width < innerWidth * 0.6 && solid(el)) found = el;
  }
  return found;
}

let last = "";
function look() {
  if (!document.body || document.hidden) return;
  const side = sidebar();
  const page = solid(document.body) ? colorOf(document.body) : null;
  const now = { side: side ? colorOf(side) : page, page };
  if (page && JSON.stringify(now) !== last) {
    last = JSON.stringify(now);
    ipcRenderer.send("eco:colors", now);
  }
}
addEventListener("DOMContentLoaded", look);
setInterval(look, LOOK_MS);
