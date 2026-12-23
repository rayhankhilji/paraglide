import { execFile } from "node:child_process";
import { existsSync, rmSync } from "node:fs";
import { join, resolve } from "node:path";
import electron from "electron";
import { Apps, launch, wanted } from "./apps.js";
import { Engine, STAYS, doctor, locate } from "./engine.js";
import { CHOICES, MODELS, Settings } from "./settings.js";
import { HOME, guard } from "./site.js";
import { switchesInput } from "./keys.js";
import { order, trouble as inWords } from "../ui/words.js";
import { Log } from "./log.js";
import { Regular } from "./regular.js";
import { Tasks } from "./tasks.js";
import { CloudEar, SPEECH, Voice } from "./speech.js";
import { Ear, HEARS } from "./voice.js";

const { BrowserWindow, Menu, Notification, Tray, WebContentsView, app, globalShortcut, desktopCapturer, ipcMain, nativeImage, nativeTheme, powerMonitor, screen, session, shell, systemPreferences } = electron;

const ROOT = resolve(import.meta.dirname, "..");
const MAC = process.platform === "darwin";
const TITLE_BAR = 44;
const WELCOME_VERSION = 3; // a higher one shows the first run again after an update
const WELCOME = { width: 960, height: 660 };
const BAR = { width: 760, height: 640 };
const CLICK_LANDS_MS = 25_000; // at most: until the client says it has clicked
const HAND_RESTS_MS = 310; // just less than the client waits for, before it clicks
const POINTER_MS = 16;
const HANDS_FREE_S = 2; // typing nothing for this long: a question may take the keyboard
const READY_WAIT_MS = 30_000;
const DEAF_MS = 60_000;
const LINGERS_MS = 45_000;
const page = (name) => join(ROOT, "ui", `${name}.html`);
const local = { preload: join(ROOT, "main/preload.cjs"), contextIsolation: true, sandbox: true };

// A second copy shows the first one's window. quit() would let it start up
// first: it would never leave, and would empty the log of the one that runs.
if (!app.requestSingleInstanceLock()) app.exit();
// Paraglide answers aloud when it was spoken to, with no click first.
app.commandLine.appendSwitch("autoplay-policy", "no-user-gesture-required");

let settings, engine, log, apps, main, site, bar, sky, sheets, welcome, tray;
let shortcut = null;
let talkKeys = null;
let ear = null;
let before = null; // the ear before it, for what that had not written down yet
let names = []; // people the user may speak of
let deafUntil = 0; // the service that hears did not answer: this computer hears until then
let voice = null;
let saying = new AbortController();
let handsFree = false;
let live = false; // the model itself hears and speaks
const WAITS_MS = 14 * 60_000; // the brain waits 15 minutes for an answer
let waiting = false; // it asked the user something
let forPointer = 0; // namely, for the pointer: when
let glass = null; // where the bar is in its window, and so where it takes clicks
let panels = []; // where the panels are in theirs
const taking = new Map(); // window -> it takes clicks now
let inked = 0; // drawings on the screen
let hits = []; // what the bar offers right now
let allowed = null; // what macOS lets Paraglide do, once it is everything
let asked = 0; // goes up with every request and every stop
const tasks = new Tasks();
let trouble = null; // why the engine last stopped
let landing = null; // our own click, on its way to something under the bar
let hand = { x: 0, y: 0, at: 0 }; // where the pointer is, and when the user last moved it there
let quitting = false;
let spoken = false; // the last request was, and so is the answer

const tell = (win, name, data) => win && !win.isDestroyed() && win.webContents.send(`eco:${name}`, data);
const nameOf = (keys) => keys.replace("Control", MAC ? "⌃" : "Ctrl").replace("Alt", MAC ? "⌥" : "Alt").replace("Shift", MAC ? "⇧" : "Shift").replace("Command", "⌘").replaceAll("+", MAC ? "" : " ");

// ---- EcoGPT

function openMain() {
  if (main && !main.isDestroyed()) return main.show();
  main = new BrowserWindow({
    width: 1240, height: 820, minWidth: 480, minHeight: 520, show: false, title: "EcoGPT",
    titleBarStyle: "hidden", trafficLightPosition: { x: 16, y: 15 },
    ...(MAC ? {} : { titleBarOverlay: overlayColors() }),
    backgroundColor: nativeTheme.shouldUseDarkColors ? "#212121" : "#fbfcfd",
    webPreferences: local,
  });
  site = new WebContentsView({ webPreferences: { partition: "persist:ecogpt", preload: join(ROOT, "main/side.cjs"), contextIsolation: true, sandbox: true } });
  site.setBackgroundColor(nativeTheme.shouldUseDarkColors ? "#212121" : "#fbfcfd");
  main.contentView.addChildView(site);
  const fit = () => {
    const { width, height } = main.getContentBounds();
    site.setBounds({ x: 0, y: TITLE_BAR, width, height: height - TITLE_BAR });
  };
  fit();
  main.on("resize", fit);
  guard(site.webContents, session.fromPartition("persist:ecogpt"));
  const place = () => tell(main, "place", { back: site.webContents.navigationHistory.canGoBack(), forward: site.webContents.navigationHistory.canGoForward() });
  site.webContents.on("did-navigate", place);
  site.webContents.on("did-navigate-in-page", place);
  // A failed load "finishes" too, with Chromium's own error page.
  let failed = false;
  const reach = () => {
    site.setVisible(!failed && !inSettings);
    tell(main, "online", !failed);
  };
  site.webContents.on("did-start-navigation", (e) => e.isMainFrame && !e.isSameDocument && (failed = false));
  site.webContents.on("did-fail-load", (_e, code, _why, _url, top) => {
    if (top && code !== -3) failed = true; // -3: replaced by another load
  });
  view = (settingsOpen) => {
    inSettings = settingsOpen;
    reach();
    (settingsOpen ? main : site).webContents.focus();
  };
  site.webContents.on("did-stop-loading", reach);
  main.webContents.once("did-finish-load", reach);
  // The page would go on (and keep the microphone) without its window.
  const { webContents } = site;
  main.on("closed", () => webContents.close());
  main.loadFile(page("shell"));
  site.webContents.loadURL(HOME);
  main.once("ready-to-show", () => main.show());
}

let inSettings = false;
let view = () => {};
function openSettings() {
  openMain();
  if (main.webContents.isLoading()) main.webContents.once("did-finish-load", () => tell(main, "settings"));
  else tell(main, "settings");
}

/** The title bar carries on the sidebar, whatever theme the page is in. */
const COLOR = /^rgb\(\d{1,3}, \d{1,3}, \d{1,3}\)$/;
ipcMain.on("eco:colors", (e, { side, page: behind } = {}) => {
  if (e.sender !== site?.webContents || !COLOR.test(side) || !COLOR.test(behind)) return;
  site.setBackgroundColor(behind);
  tell(main, "colors", { side });
});

const overlayColors = () => ({ color: "#00000000", symbolColor: nativeTheme.shouldUseDarkColors ? "#ffffff" : "#172c33", height: TITLE_BAR });

// ---- Paraglide's bar and cursor

function overlay(name, options) {
  const win = new BrowserWindow({
    show: false, frame: false, transparent: true, hasShadow: false, resizable: false, movable: false, skipTaskbar: true,
    fullscreenable: false, acceptFirstMouse: true, ...(MAC ? { type: "panel" } : {}), webPreferences: { ...local, backgroundThrottling: false }, ...options,
  });
  win.setAlwaysOnTop(true, "screen-saver");
  // Without the last option macOS takes EcoGPT off the Dock and the menu bar,
  // and its other windows fall behind. A panel needs none of that.
  win.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true, skipTransformProcessType: true });
  // The model sees the screen without Paraglide's own marks on it. The Mac
  // client leaves these windows out itself, so there they stay in the user's
  // own screenshots.
  if (process.platform === "win32") win.setContentProtection(true);
  win.on("close", (e) => quitting || e.preventDefault());
  win.loadFile(page(name));
  return win;
}

function makeOverlays() {
  bar = overlay("bar", BAR);
  sky = overlay("sky", { focusable: false, enableLargerThanScreen: true, roundedCorners: false }); // over the menu bar too
  sky.setIgnoreMouseEvents(true);
  bar.on("blur", () => engine.hold(false));
  bar.on("hide", () => engine.hold(false));
  sheets = overlay("sheets", { enableLargerThanScreen: true, roundedCorners: false, ...(MAC ? { focusable: false } : {}) });
  sheets.on("blur", () => engine.hold(false));
  for (const win of [bar, sky]) win.webContents.once("did-finish-load", setUp);
  for (const win of [bar, sheets]) mouse(win, false);
}

const setUp = () => {
  const { stt, live } = settings.model ?? {};
  tell(sky, "setup", { trail: settings.get("trail") });
  const key = speechKey();
  const chosen = settings.get("voice");
  // A voice of this computer, picked by name, stays the one.
  const { voices } = SPEECH.openrouter;
  voice = key && (!chosen || Object.hasOwn(voices, chosen)) ? new Voice(key, chosen || Object.keys(voices)[0], { rate: settings.get("rate") }) : null;
  tell(bar, "setup", { voice: chosen, cloud: Boolean(voice), rate: settings.get("rate"), mic: HEARS || Boolean(key) || Boolean(STAYS && stt), talk: HEARS || Boolean(STAYS && live), open: shortcut && nameOf(shortcut), speak: talkKeys && nameOf(talkKeys) });
};

function speechKey() {
  try {
    return settings.speechKey;
  } catch {
    return null; // said when a task needs it
  }
}

/** While Paraglide types, its keys must reach the app underneath, and its own
 * text box must not look like a password being typed. */
function letGo() {
  engine.hold(false);
  for (const win of [bar, sheets]) {
    if (MAC) win.setFocusable(false);
    win.blur();
    mouse(win, false);
  }
}

/** Paraglide clicks with the same pointer the user has, once their hand is
 * still: its own bar must not be what it hits then. A hand that moves keeps
 * the bar, and the Stop button on it. */
function stepAside(spots) {
  landing = { spots, until: Date.now() + CLICK_LANDS_MS };
  if (letsThrough()) for (const win of [bar, sheets]) mouse(win, false);
}
const letsThrough = () => landing !== null && Date.now() < landing.until && Date.now() - hand.at > HAND_RESTS_MS;
function track({ x, y }) {
  if (x === hand.x && y === hand.y) return;
  const ours = landing?.spots.some((s) => Math.hypot(x - s.x, y - s.y) < 4);
  hand = { x, y, at: ours ? hand.at : Date.now() };
}
/** Whether this point is on something of ours in that window. */
const isOn = (win, { x, y }) => {
  if (!win.isVisible()) return false;
  const b = win.getBounds();
  return (win === bar ? [glass] : panels).some((r) => r && x >= b.x + r.x && x < b.x + r.x + r.width && y >= b.y + r.y && y < b.y + r.y + r.height);
};
const onGlass = (at) => isOn(bar, at) || isOn(sheets, at);

/** Outside the glass, the mouse goes to whatever is underneath. */
function mouse(win, over) {
  // Linux can't let clicks through part of a window: there it is cut to size.
  if (process.platform === "linux") return;
  taking.set(win, over);
  win.setIgnoreMouseEvents(!over);
}
/** Watched from here: a window that gave up the keyboard is told nothing
 * about the pointer, and would let the click on it through. */
let watching;
function watchPointer() {
  clearInterval(watching);
  watching = setInterval(() => {
    const ours = [bar, sheets];
    if (!ours.some((win) => win.isVisible())) return clearInterval(watching), ours.forEach((win) => mouse(win, false));
    const at = screen.getCursorScreenPoint();
    track(at);
    for (const win of ours) {
      const over = !letsThrough() && isOn(win, at);
      if (over !== taking.get(win)) mouse(win, over);
    }
  }, POINTER_MS);
}

function takeKeys(win = bar) {
  // What the user types here must not mix with what Paraglide types.
  engine.hold(true);
  if (MAC) win.setFocusable(true);
  win.show();
  win.focus();
}

function placeOverlays() {
  const d = screen.getDisplayNearestPoint(screen.getCursorScreenPoint());
  const a = d.workArea;
  bar.setBounds({ ...BAR, x: Math.round(a.x + (a.width - BAR.width) / 2), y: a.y + a.height - BAR.height });
  sky.setBounds(d.bounds);
  if (!sheets.isVisible()) sheets.setBounds(a); // open panels stay where the user has them
}

/** The panels are there as long as there is one. */
function showPanels() {
  if (sheets.isVisible()) return;
  sheets.setBounds(screen.getDisplayMatching(bar.getBounds()).workArea);
  if (MAC) sheets.setFocusable(false);
  sheets.showInactive();
  bar.moveTop();
  watchPointer();
}
const NOT_THERE = { op: "pressed", ok: false };

/** The user's hand on a panel. The engine may have gone to rest since. */
async function onSheet({ id, kind, values, part, n, direct }) {
  const event = { id: String(id), kind, values: Object(values), ...(kind === "press" ? { part: String(part), n: Number(n) || 0 } : {}) };
  if (kind !== "press") return void engine.send("sheet.event", event);
  letGo(); // its lines type and click too
  if (!direct) {
    if (!bar.isVisible()) placeOverlays(), sky.showInactive(), showQuietly();
    watchPointer();
    tell(bar, "pressed");
  }
  const problem = await ready();
  if (!problem && engine.send("sheet.event", event)) return bar.isVisible() || restLater();
  tell(sheets, "sheet", { ...NOT_THERE, id, part: { id: part }, n });
  if (problem && (problem.fix || !direct)) tell(bar, "problem", { text: problem.problem, fix: problem.fix });
}

/** With the bar away, a pressed button leaves the engine up for a while: the
 * next press is often close behind. */
let resting;
function restLater() {
  clearTimeout(resting);
  resting = setTimeout(() => bar.isVisible() || tasks.busy || engine.rest(), LINGERS_MS);
}

function summon(name) {
  if (!bar.isVisible()) {
    placeOverlays();
    sky.showInactive();
    if (settings.model) wake();
  }
  if (name === "talk") showQuietly(); // the hands and the keyboard stay where they are
  else takeKeys();
  watchPointer();
  tell(bar, name);
  tell(welcome, "tried", name);
}
const showQuietly = () => {
  if (MAC) bar.setFocusable(false);
  bar.showInactive();
};
const toggle = () => summon("toggle");

/** Its time has come. Never into something else: then it waits a little. */
function startByItself({ do: text, say }) {
  if (tasks.busy || waiting || (bar.isVisible() && !handsFree) || (text && !settings.model)) return false;
  if (!bar.isVisible()) {
    placeOverlays();
    sky.showInactive();
    if (text) wake();
    showQuietly();
    watchPointer();
  }
  tell(bar, "due", { text, say });
  if (say && Notification.isSupported()) new Notification({ title: "Paraglide", body: say, silent: true }).show(); // it stays when nobody is there
  return true;
}
const talk = () => summon("talk");

const PROBLEMS = {
  missing: () => "Paraglide's engine isn't part of this build yet. Build it first, then open EcoGPT again.",
  failed: inWords.crashed,
};

function wireEngine() {
  // Points on the desktop, as the cursor's window counts them.
  const here = (at) => ({ x: at.x - sky.getBounds().x, y: at.y - sky.getBounds().y });
  engine.on("state", (state, detail) => {
    if (state !== "starting") {
      live = false;
      tasks.forget();
    }
    if (state === "ready") remember();
    if (state === "off") tell(bar, "off");
    trouble = PROBLEMS[state]?.(detail) ?? null;
    if (trouble) tell(bar, "problem", { text: trouble });
    if (state !== "ready" && state !== "starting") tell(sky, "rest"), tell(sheets, "settle");
  });
  engine.on("message", (type, data) => {
    if (type === "task.updated") {
      if (!tasks.heard(data)) return;
      if (!tasks.busy) landing = null;
      waiting = data.waiting === true;
      if (tasks.busy) forPointer = 0;
    }
    if (type === "speech.names") return void ((names = data.names), ear && (ear.names = known()));
    if (type === "live.state") live = data.on;
    if (type === "confirm.request" && !bar.isVisible()) showQuietly(); // a panel's button can need a yes
    if (type === "sheet.update") {
      if (data.op === "show") showPanels();
      tell(sheets, "sheet", data);
    }
    if (type === "computer.label.updated" && ["Listening", "Paused"].includes(data.label)) tell(sheets, "settle");
    // While a task goes on, its Stop button has to stay.
    if (type === "error") {
      const text = inWords.failed(data.message);
      if (data.code === "needs_pointer") return (forPointer = Date.now()), tell(bar, "problem", { text, fix: "pointer" });
      return tasks.busy && data.code !== "client" ? tell(bar, "note", text) : tell(bar, "problem", { text });
    }
    // Before the client has it: the relay passes a message on after this.
    const under = type === "computer.commands" ? data.cmds.flatMap(({ at }) => (at && onGlass(at) ? [at] : [])) : [];
    if (under.length) stepAside(under);
    if (type === "computer.commands") data = { steps: data.cmds.map(({ line, at, draws }) => ({ line, draws, at: at && here(at) })) };
    tell(bar, "event", { type, data });
    tell(sky, "event", { type, data });
  });
  engine.on("line", (l) => log.add(l));
  engine.on("blocked", () => {
    allowed = null;
    engine.halt();
    tell(sky, "rest");
    tell(bar, "problem", { text: "Your Mac blocked that click.", fix: "permissions" });
  });
  engine.on("landed", () => (landing = null));
  engine.on("voice", (pcm) => tell(bar, "voice", pcm));
  engine.on("move", (at) => tell(sky, "move", here(at)));
  engine.on("draw", (d) => {
    if (d.verb === "answer") return tell(bar, "answer", d.text);
    if (d.rect) d = { ...d, rect: { ...d.rect, ...here(d.rect) } };
    tell(sky, "draw", { ...d, at: d.at && here(d.at), points: d.points?.map(here) });
  });
  // Escape twice, from any app.
  engine.on("escaped", () => ((landing = null), tell(bar, "leave")));
}

/** What the model should know about this person and this moment. It is also
 * what lets it remember the last few tasks: "now the other one". */
function remember() {
  engine.send("memory.set", { aloud: handsFree || spoken, ...(handsFree ? { open_mic: true } : {}), text: [
    "I use Paraglide in the EcoGPT desktop app.",
    settings.get("about") && `About me: ${settings.get("about")}`,
  ].filter(Boolean).join("\n") });
}

const runs = () => join(app.getPath("logs"), "runs");
const options = () => ({ ...settings.engineOptions(), runs: settings.get("record") ? runs() : undefined, regular: regularFile() });
const regularFile = () => join(app.getPath("userData"), "regular.json");

/** The user lets it use the pointer from now on: the task that asked goes on. */
async function usePointer(text) {
  forPointer = 0;
  await settings.set("where", "pointer");
  try {
    engine.change(options());
  } catch {
    // Said by take(): the key can't be read.
  }
  return take(text);
}

/** A changed setting counts from the next request on. */
function restart() {
  engine.stop();
  waiting = false;
  forPointer = 0; // the brain that asked is gone
  tell(bar, "forget");
  tell(sheets, "clear", false); // and so is what their buttons do
  try {
    engine.warm(options());
    if (bar.isVisible()) wake();
  } catch {
    // Said when it is needed: the bar asks for the key again.
  }
}

/** Starts what a task needs. False when the saved key can't be read. */
function wake() {
  try {
    engine.open(options());
    return true;
  } catch {
    return false;
  }
}

/** What macOS still holds back, by name. */
async function lacking() {
  if (!settings.acts || allowed || !engine.paths.client) return [];
  const has = await doctor(engine.paths.client, true);
  if (has.screen && has.control) allowed = has;
  return Object.keys(has).filter((k) => !has[k]);
}

const NEEDS = { screen: "see your screen", control: "click and type" };

/** Ready to take a task: nothing, or { problem, fix } to show. */
async function ready() {
  if (!settings.model) return { problem: "Choose what powers Paraglide first.", fix: "model" };
  const missing = await lacking();
  if (missing.length) return { problem: `Your Mac doesn't let Paraglide ${missing.map((k) => NEEDS[k]).join(" or ")} yet.`, fix: "permissions" };
  if (engine.state !== "ready" && !wake()) return { problem: "The saved key can't be read any more. Paste it again.", fix: "model" };
  if (engine.state === "starting") {
    await new Promise((ok) => {
      const late = setTimeout(() => engine.rest("failed", "It took too long to start. Try again."), READY_WAIT_MS);
      engine.once("state", () => (clearTimeout(late), ok()));
    });
  }
  return engine.state === "ready" ? null : { problem: trouble ?? "Paraglide stopped. Try again." };
}

/** Do what was asked: { opened }, { problem, fix } or {}. */
async function take(text) {
  if (Date.now() - forPointer < WAITS_MS && (order(text) === "yes" || /^(yes,? )?use (my|the) pointer\W*$/i.test(text))) return usePointer(text);
  const mine = ++asked;
  tell(sky, "wipe");
  // Said to the task that is on, or an answer to it: that is for the model.
  // Else, opening something by name needs no model, no key and no permission.
  const open = STAYS && (tasks.busy || waiting) ? null : wanted(text);
  const target = open && apps.find(open.name);
  if (target) {
    launch(shell, target);
    if (!open.more) return { opened: target.name };
  }
  const problem = await ready();
  if (mine !== asked) return { stopped: true };
  if (problem) return problem;
  const taken = engine.ask(text.slice(0, 4000));
  letGo(); // after it: this lets waiting lines through
  if (!taken) return { problem: "Paraglide is still busy with the last thing." };
  return {};
}

/** Names no recognizer spells right by itself. */
const known = () => [...new Set([...names, ...apps.all.map((a) => a.name)])];
// "Open Spotify" is all there is to say: no need to wait for more.
const isAll = (text) => {
  const open = wanted(text);
  return Boolean(open && !open.more && apps.find(open.name));
};

/** Turn what the microphone hears into words. */
async function listen() {
  const last = ear ?? before;
  ear?.drop();
  ear = before = null;
  const key = Date.now() > deafUntil && speechKey();
  if (key) {
    const mine = (ear = new CloudEar(key, {
      names: known(), after: last instanceof CloudEar ? last : undefined,
      heard: (text, final, settled) => {
        if (final && ear === mine) ear = null;
        tell(bar, "heard", { text, final, settled, whole: isAll(text) });
      },
      failed: async (why) => {
        log.add(`speech: ${why}`);
        if (ear === mine) ear = null;
        deafUntil = Date.now() + DEAF_MS;
        // This computer takes over, or says why it can't.
        const problem = HEARS || settings.model?.stt ? await listen() : { problem: "Paraglide can't hear you right now. Check your connection, or type it." };
        if (problem) tell(bar, "deaf", problem);
      },
    }));
    return null;
  }
  if (!HEARS || !engine.paths.client) return ready();
  const mine = (ear = new Ear(engine.paths.client, apps.all.map((a) => a.name), {
    heard: (text, final) => {
      if (final && ear === mine) ear = null;
      tell(bar, "heard", { text, final, whole: isAll(text) });
    },
    failed: (why) => {
      if (ear === mine) ear = null;
      tell(bar, "deaf", why === "denied" ? { problem: "Speech recognition is off for EcoGPT.", fix: "speech" }
        : { problem: "Your Mac can't turn speech into text yet. Turn on Dictation in System Settings, under Keyboard.", fix: "dictation" });
    },
  }));
  return null;
}

const icons = new Map();
async function iconOf(path) {
  if (!icons.has(path)) {
    const find = process.platform === "linux" ? Promise.reject() : MAC ? nativeImage.createThumbnailFromPath(path, { width: 64, height: 64 }) : app.getFileIcon(path);
    icons.set(path, find.catch(() => app.getFileIcon(path)).then((i) => i.toDataURL(), () => null));
  }
  return icons.get(path);
}

// ---- first run

const STEPS = ["hello", "model", "permissions", "ready"];

function openWelcome(step = STEPS.includes(settings.data.step) ? settings.data.step : "hello") {
  if (welcome && !welcome.isDestroyed()) return tell(welcome, "step", step), welcome.show();
  welcome = new BrowserWindow({
    ...WELCOME, resizable: false, maximizable: false, fullscreenable: false, show: false, title: "EcoGPT",
    titleBarStyle: "hidden", trafficLightPosition: { x: 20, y: 20 }, ...(MAC ? {} : { titleBarOverlay: { color: "#00000000", symbolColor: "#ffffff", height: TITLE_BAR } }),
    backgroundColor: "#04070f", webPreferences: local,
  });
  welcome.loadFile(page("welcome"), { hash: step });
  welcome.once("ready-to-show", () => welcome.show());
}

/** A small card next to System Settings while something is turned on there. */
function besideSettings(small) {
  const { workArea: a } = screen.getDisplayMatching(welcome.getBounds());
  const [width, height] = small ? [360, 420] : [WELCOME.width, WELCOME.height];
  const x = small ? a.x + a.width - width - 24 : a.x + (a.width - width) / 2;
  welcome.setAlwaysOnTop(small === true, "floating");
  welcome.setBounds({ x: Math.round(x), y: Math.round(a.y + (a.height - height) / 2), width, height }, true);
  if (!small) app.focus({ steal: true });
}

const openApp = () => (settings.data.welcomed === WELCOME_VERSION ? openMain() : openWelcome());

async function permissions(nudge) {
  return { ...(await doctor(engine.paths.client, nudge)), voice: systemPreferences.getMediaAccessStatus("microphone") === "granted" };
}

const PANE = "x-apple.systempreferences:com.apple.preference.security?Privacy_";
const BUNDLE_ID = "com.ecogpt.desktop";
/** This app as Finder shows it, to drag into a list it isn't on yet. */
const BUNDLE = MAC ? resolve(process.execPath, "../../..") : process.execPath;

/** A switch left by an older copy of the app shows as on and does nothing.
 * Take this app's own entry off the list, then ask afresh. */
const PANES = { screen: "ScreenCapture", control: "Accessibility" };
const SERVICES = { screen: ["ScreenCapture"], control: ["Accessibility", "PostEvent"] };
const again = async (what) => {
  for (const s of SERVICES[what] ?? []) await new Promise((ok) => execFile("tccutil", ["reset", s, BUNDLE_ID], ok));
  allowed = null;
  return grant[what]();
};

const grant = {
  // Asking for a picture first is what puts EcoGPT on the list.
  screen: async () => void (await desktopCapturer.getSources({ types: ["screen"] }).catch(() => {})),
  control: () => systemPreferences.isTrustedAccessibilityClient(true),
  voice: async () => (await systemPreferences.askForMediaAccess("microphone")) || shell.openExternal(`${PANE}Microphone`),
  speech: () => shell.openExternal(`${PANE}SpeechRecognition`),
  dictation: () => shell.openExternal("x-apple.systempreferences:com.apple.Keyboard-Settings.extension"),
};

// ---- what the pages may ask for

const around = (r) => ({ x: Math.max(0, r.x - 20), y: Math.max(0, r.y - 20), width: r.width + 40, height: r.height + 44 });

function wirePages() {
  const from = (who) => (e) => [who()].flat().some((win) => win && !win.isDestroyed() && e.sender === win.webContents);
  const on = (name, who, f) => ipcMain.on(`eco:${name}`, (e, data) => from(who)(e) && f(data));
  const answer = (name, who, f) => ipcMain.handle(`eco:${name}`, (e, data) => (from(who)(e) ? f(data) : undefined));
  const theBar = () => bar;
  const theWelcome = () => welcome;
  const theMain = () => main;
  const theModelPages = () => [welcome, main];
  const powers = () => ({
    model: settings.model && settings.data.model,
    models: Object.fromEntries(Object.entries(MODELS).map(([id, m]) => [id, { name: m.name, hint: m.hint, live: Boolean(m.live), key: !m.env || Boolean(settings.data.keys?.[id]) }])),
    acts: settings.acts, voice: HEARS, mac: MAC, canCloud: Boolean(settings.model) && Object.hasOwn(SPEECH, settings.data.model), cloud: speechKey() ? SPEECH[settings.data.model].voices : null,
  });

  on("room", theBar, (r) => {
    glass = Object.fromEntries(["x", "y", "width", "height"].map((k) => [k, Math.round(Number(r[k]) || 0)]));
    // On Linux the window is cut to the glass and its shadow.
    if (process.platform === "linux") bar.setShape([around(glass)]);
    tell(sheets, "foot", BAR.height - glass.y);
  });
  on("panels", () => sheets, (rects) => {
    panels = rects.map((r) => Object.fromEntries(["x", "y", "width", "height"].map((k) => [k, Math.round(Number(r[k]) || 0)])));
    if (!panels.length) return sheets.hide();
    if (process.platform === "linux") sheets.setShape(panels.map(around));
  });
  on("sheet", () => sheets, onSheet);
  on("type", () => sheets, () => takeKeys(sheets));
  on("hidden", theBar, () => {
    asked++;
    ear?.drop();
    ear = before = null;
    saying.abort();
    saying = new AbortController();
    bar.hide();
    if (panels.length) restLater();
    else engine.rest();
    // What it drew stays until it has been read.
    if (inked) tell(sky, "away");
    else sky.hide();
  });
  on("inked", () => sky, (left) => {
    inked = Number(left) || 0;
    if (!inked && !bar.isVisible()) sky.hide();
  });
  on("stop", theBar, () => (asked++, (landing = null), tasks.drop(), engine.halt(), tell(sky, "wipe")));
  on("free", theBar, (yes) => ((handsFree = yes === true), handsFree && letGo(), remember()));
  on("focus", theBar, () => takeKeys());
  on("back", theBar, letGo);
  on("asks", theBar, () => powerMonitor.getSystemIdleTime() >= HANDS_FREE_S && takeKeys());
  on("dismiss", theBar, () => ((waiting = false), (forPointer = 0), engine.halt()));
  on("confirm", theBar, ({ confirm_id, approved }) => (engine.send("confirm.reply", { confirm_id, approved: approved === true }), letGo()));
  on("fix", theBar, (what) => (STEPS.includes(what) ? openWelcome(what) : Object.hasOwn(grant, what) && grant[what]()));
  answer("search", theBar, async (text) => {
    hits = apps.search(String(text));
    return Promise.all(hits.map(async ({ name, path, url }) => ({ name, site: Boolean(url), icon: path ? await iconOf(path) : null })));
  });
  answer("open", theBar, (i) => hits[i] && launch(shell, hits[i]));
  answer("ask", theBar, ({ text, aloud }) => {
    if (spoken !== (spoken = aloud === true)) remember();
    return take(String(text));
  });
  answer("listen", theBar, listen);
  on("audio", theBar, (pcm) => (ear ? ear.hear(pcm) : (live || !HEARS) && engine.audio(pcm)));
  // Live answers by itself; what the brain heard comes back as an ordinary task.
  on("draft", theBar, (text) => engine.draft(String(text).slice(0, 4000)));
  on("listened", theBar, () => {
    letGo();
    if (!ear) return engine.send("input.audio.end");
    const done = ear;
    ear = null; // hands-free, the next one is already on its way
    done.finish();
  });
  on("deafen", theBar, () => ((before = ear), ear?.drop(), (ear = null)));
  // A sentence aloud, in pieces as they come. False: the bar uses this computer's voice.
  answer("speak", theBar, async ({ id, text }) => {
    if (!voice) return false;
    const { signal } = saying;
    try {
      await voice.say(String(text), (pcm) => signal.aborted || tell(bar, "piece", { id, pcm }), signal);
      return true;
    } catch (e) {
      if (!signal.aborted) log.add(`voice: ${e.message}`);
      return signal.aborted;
    }
  });
  on("hush", theBar, () => (saying.abort(), (saying = new AbortController())));
  answer("talk", theBar, async (on) => {
    if (!on) return engine.send("live.stop");
    const provider = settings.model?.live;
    if (!provider || !STAYS) return { live: false };
    const problem = await ready();
    if (problem) return { live: false, ...problem };
    letGo();
    return { live: engine.send("live.start", { provider, speak: true }) };
  });

  on("go", theMain, (way) => site.webContents.navigationHistory[way === "back" ? "goBack" : "goForward"]());
  on("retry", theMain, () => site.webContents.loadURL(HOME));
  on("paraglide", theMain, toggle);
  on("talk-now", theMain, talk);
  on("view", theMain, (open) => view(open === true));
  answer("settings", theMain, async () => ({
    ...Object.fromEntries(Object.keys(CHOICES).map((name) => [name, settings.get(name)])), ...powers(),
    uses: settings.uses,
    shortcuts: { open: shortcut && nameOf(shortcut), talk: talkKeys && nameOf(talkKeys) },
    may: MAC && settings.acts && engine.paths.client ? await permissions(false) : null,
  }));
  answer("set", theMain, async ({ name, value }) => {
    const problem = await settings.set(name, value);
    if (problem) return problem;
    if (["speed", "ask", "where", "record"].includes(name)) restart();
    if (name === "record" && !value) rmSync(runs(), { recursive: true, force: true });
    setUp();
    remember();
  });
  answer("sample", theMain, async (text) => {
    const pieces = [];
    try {
      await voice?.say(String(text), (pcm) => pieces.push(pcm));
    } catch (e) {
      log.add(`voice: ${e.message}`);
      return null;
    }
    return pieces.length ? Buffer.concat(pieces) : null;
  });
  // Our own shortcuts would fire while a new one is being pressed.
  on("recording", theMain, (yes) => (yes === true ? globalShortcut.unregisterAll() : takeShortcuts()));
  answer("shortcut", theMain, ({ which, keys }) => {
    if (!["open", "talk"].includes(which) || !/^(Shift\+)?((Control|Alt|Command|Super)\+)+(Shift\+)?([A-Z0-9]|F\d{1,2}|Space)$/.test(keys)) return "Use at least one of the modifier keys, and one more.";
    const before = settings.data.shortcuts;
    if (Object.entries(before ?? {}).some(([k, v]) => k !== which && v === keys)) return "That one is taken already.";
    settings.save({ shortcuts: { ...before, [which]: keys } });
    takeShortcuts();
    if ((which === "open" ? shortcut : talkKeys) === keys) return;
    settings.save({ shortcuts: before });
    takeShortcuts();
    return "Another app uses that one.";
  });
  on("again-from", theMain, (step) => STEPS.includes(step) && openWelcome(step));
  on("try", theWelcome, toggle);
  on("at", theWelcome, (step) => STEPS.includes(step) && settings.save({ step }));
  on("small", theWelcome, besideSettings);
  on("drag", theWelcome, () => welcome.webContents.startDrag({ file: BUNDLE, icon: nativeImage.createFromPath(join(ROOT, "packaging/icon.png")).resize({ width: 64 }) }));
  on("page", theModelPages, (model) => Object.hasOwn(MODELS, model) && MODELS[model].page && shell.openExternal(MODELS[model].page));
  answer("facts", theWelcome, async () => ({
    shortcut: shortcut && nameOf(shortcut), talk: talkKeys && nameOf(talkKeys), ...powers(),
    // Run from a terminal, every permission would belong to the terminal.
    loose: MAC && !app.isPackaged,
  }));
  answer("permissions", theWelcome, (try_) => (MAC && engine.paths.client ? permissions(try_ === true) : null));
  answer("model", theModelPages, async ({ model, key }) => {
    const problem = await settings.setModel(model, key);
    if (problem) return problem;
    allowed = null;
    restart();
    setUp();
  });
  // macOS asks about each of these once. After that, only its settings can.
  answer("grant", theWelcome, async (what) => {
    if (!MAC || !Object.hasOwn(grant, what)) return;
    const before = settings.data.askedFor ?? [];
    if (Object.hasOwn(PANES, what) && before.includes(what)) return shell.openExternal(PANE + PANES[what]);
    settings.save({ askedFor: [...new Set([...before, what])] });
    await grant[what]();
  });
  on("pane", theWelcome, (what) => MAC && Object.hasOwn(PANES, what) && shell.openExternal(PANE + PANES[what]));
  answer("again", theWelcome, (what) => MAC && app.isPackaged && Object.hasOwn(SERVICES, what) && again(what));
  on("finish", theWelcome, () => {
    settings.save({ welcomed: WELCOME_VERSION, step: null });
    openMain();
    welcome.close();
  });
}

function makeMenus() {
  const paraglide = [
    { label: "Open Paraglide", accelerator: shortcut ?? undefined, registerAccelerator: false, click: toggle },
    { label: "Hands-Free", accelerator: talkKeys ?? undefined, registerAccelerator: false, click: talk },
    { type: "separator" },
    { label: "Settings…", accelerator: "CmdOrCtrl+,", click: openSettings },
    { label: "Show Log", click: () => shell.showItemInFolder(log.path) },
  ];
  Menu.setApplicationMenu(Menu.buildFromTemplate([
    ...(MAC ? [{ role: "appMenu" }] : []),
    { label: "File", submenu: [{ label: "New Chat", accelerator: "CmdOrCtrl+N", click: () => (openMain(), site.webContents.loadURL(HOME)) }, { type: "separator" }, { role: MAC ? "close" : "quit" }] },
    { role: "editMenu" },
    { label: "View", submenu: [{ label: "Reload", accelerator: "CmdOrCtrl+R", click: () => site?.webContents.reload() }, { role: "togglefullscreen" }] },
    { label: "Paraglide", submenu: paraglide },
    { role: "windowMenu" },
  ]));
  tray ??= new Tray(nativeImage.createFromPath(join(ROOT, "packaging/tray.png")));
  tray.setToolTip("EcoGPT");
  tray.setContextMenu(Menu.buildFromTemplate([{ label: "Open EcoGPT", click: openMain }, ...paraglide, { type: "separator" }, { role: "quit" }]));
}

/** The two ways in, from any app: as the user set them, or the first free one. */
function takeShortcuts() {
  globalShortcut.unregisterAll();
  const usual = switchesInput() ? ["Alt", "Control"] : ["Control", "Alt"];
  const first = (chosen, shift, f) => [chosen, ...usual.map((k) => `${k}+${shift}Space`)].filter(Boolean).find((keys) => globalShortcut.register(keys, f)) ?? null;
  shortcut = first(settings.data.shortcuts?.open, "", toggle);
  talkKeys = first(settings.data.shortcuts?.talk, "Shift+", talk);
  makeMenus();
  setUp();
}

app.whenReady().then(() => {
  settings = new Settings(join(app.getPath("userData"), "settings.json"));
  log = new Log(join(app.getPath("logs"), "paraglide.log"));
  engine = new Engine(locate(process.resourcesPath, existsSync(join(ROOT, "../src/paraglide")) ? resolve(ROOT, "..") : ROOT));
  apps = new Apps();
  takeShortcuts();
  // The first question shouldn't wait for the engine.
  if (settings.model) {
    try {
      engine.warm(options());
    } catch {
      // Said when it is needed: the bar asks for the key again.
    }
  }
  // The local pages ask for one thing only: the bar's microphone.
  session.defaultSession.setPermissionRequestHandler((c, permission, done) => done(permission === "media" && c === bar?.webContents));
  wireEngine();
  wirePages();
  makeOverlays();
  new Regular(regularFile(), startByItself).run();
  nativeTheme.on("updated", () => !MAC && main && !main.isDestroyed() && main.setTitleBarOverlay(overlayColors()));
  openApp();
});

app.on("second-instance", openApp);
app.on("activate", openApp);
// Paraglide stays a shortcut away when the window is closed; Quit quits.
app.on("window-all-closed", () => {});
app.on("before-quit", () => (quitting = true));
app.on("will-quit", () => {
  clearInterval(watching); // the bar it asks about is gone, and an error would hold the app open
  globalShortcut.unregisterAll();
  engine?.stop();
});
