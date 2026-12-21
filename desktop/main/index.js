import { existsSync } from "node:fs";
import { join, resolve } from "node:path";
import electron from "electron";
import { Engine, locate } from "./engine.js";
import { MODELS, Settings } from "./settings.js";
import { HOME, guard } from "./site.js";

const { BrowserWindow, Menu, Tray, WebContentsView, app, globalShortcut, desktopCapturer, ipcMain, nativeImage, nativeTheme, screen, session, shell, systemPreferences } = electron;

const ROOT = resolve(import.meta.dirname, "..");
const MAC = process.platform === "darwin";
const TITLE_BAR = 44;
const BAR = { width: 520, height: 400 };
const SHORTCUTS = ["Control+Space", "Control+Shift+Space"];
const page = (name) => join(ROOT, "ui", `${name}.html`);
const local = { preload: join(ROOT, "main/preload.cjs"), contextIsolation: true, sandbox: true };

if (!app.requestSingleInstanceLock()) app.quit();

let settings, engine, main, site, bar, sky, welcome, tray;
let shortcut = null;
let engineState = "off";
let asked = 0; // goes up with every request and every stop
let busy = false;
let quitting = false;

const tell = (win, name, data) => win && !win.isDestroyed() && win.webContents.send(`eco:${name}`, data);
const nameOf = (keys) => keys.replace("Control", MAC ? "⌃" : "Ctrl").replace("Shift", MAC ? "⇧" : "Shift").replaceAll("+", MAC ? "" : " ");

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
  site = new WebContentsView({ webPreferences: { partition: "persist:ecogpt", contextIsolation: true, sandbox: true } });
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
    site.setVisible(!failed);
    tell(main, "online", !failed);
  };
  site.webContents.on("did-start-navigation", (e) => e.isMainFrame && !e.isSameDocument && (failed = false));
  site.webContents.on("did-fail-load", (_e, code, _why, _url, top) => {
    if (top && code !== -3) failed = true; // -3: replaced by another load
  });
  site.webContents.on("did-stop-loading", reach);
  main.webContents.once("did-finish-load", reach);
  // The page would go on (and keep the microphone) without its window.
  const { webContents } = site;
  main.on("closed", () => webContents.close());
  main.loadFile(page("shell"));
  site.webContents.loadURL(HOME);
  main.once("ready-to-show", () => main.show());
}

const overlayColors = () => ({ color: "#00000000", symbolColor: nativeTheme.shouldUseDarkColors ? "#ffffff" : "#172c33", height: TITLE_BAR });

// ---- Paraglide's bar and cursor

function overlay(name, options) {
  const win = new BrowserWindow({
    show: false, frame: false, transparent: true, hasShadow: false, resizable: false, movable: false, skipTaskbar: true,
    fullscreenable: false, ...(MAC ? { type: "panel" } : {}), webPreferences: { ...local, backgroundThrottling: false }, ...options,
  });
  win.setAlwaysOnTop(true, "screen-saver");
  win.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
  // The model sees the screen without Paraglide's own marks on it.
  win.setContentProtection(true);
  win.on("close", (e) => quitting || e.preventDefault());
  win.loadFile(page(name));
  return win;
}

function makeOverlays() {
  bar = overlay("bar", BAR);
  sky = overlay("sky", { focusable: false });
  sky.setIgnoreMouseEvents(true);
  bar.webContents.once("did-finish-load", () => setUpBar());
  mouse(false);
}

const setUpBar = () => tell(bar, "setup", { voice: Boolean(settings.stt) });

/** Outside the glass, the mouse goes to whatever is underneath. */
function mouse(over) {
  // Linux can't watch the pointer through a window: there the window is cut to size.
  if (process.platform !== "linux") bar.setIgnoreMouseEvents(!over, { forward: true });
}

function placeOverlays() {
  const d = screen.getDisplayNearestPoint(screen.getCursorScreenPoint());
  bar.setBounds({ ...BAR, x: Math.round(d.workArea.x + (d.workArea.width - BAR.width) / 2), y: d.workArea.y });
  sky.setBounds(d.bounds);
}

function toggle() {
  if (!bar.isVisible()) {
    placeOverlays();
    bar.show();
    sky.showInactive();
  }
  tell(bar, "toggle");
  if (settings.data.model) ready();
}

const PROBLEMS = {
  missing: () => "Paraglide's engine isn't part of this build yet. Build it first, then open EcoGPT again.",
  failed: (why) => `Paraglide stopped. ${why ?? "Try again."}`.slice(0, 280),
};

function wireEngine() {
  // Points on the desktop, as the cursor's window counts them.
  const here = (at) => ({ x: at.x - sky.getBounds().x, y: at.y - sky.getBounds().y });
  engine.on("state", (state, detail) => {
    engineState = state;
    if (state !== "starting") busy = false;
    if (state === "off") tell(bar, "off");
    if (PROBLEMS[state]) tell(bar, "problem", PROBLEMS[state](detail));
    if (state !== "ready" && state !== "starting") tell(sky, "rest");
  });
  engine.on("message", (type, data) => {
    if (type === "task.updated") busy = data.state === "active" || data.state === "queued";
    // While a task goes on, its Stop button has to stay.
    if (type === "error") return tell(bar, busy && data.code !== "client" ? "note" : "problem", data.message ?? "That didn't work. Try again.");
    if (type === "computer.commands") data = { steps: data.cmds.map(({ line, at }) => ({ line, at: at && here(at) })) };
    tell(bar, "event", { type, data });
    tell(sky, "event", { type, data });
  });
  engine.on("move", (at) => tell(sky, "move", here(at)));
  engine.on("ink", (d) => {
    const { x, y } = here({ x: 0, y: 0 });
    const params = Object.fromEntries(Object.entries(d.params).map(([k, v]) => [k, /^x\d?$/.test(k) ? v + x : /^y\d?$/.test(k) ? v + y : v]));
    tell(sky, "ink", { ...d, params });
  });
}

/** Ready to take a task, or why not. */
async function ready() {
  if (engineState === "ready") return null;
  if (engineState !== "starting") {
    try {
      engine.start(settings.engineOptions());
    } catch {
      return openWelcome("model"), "The saved key can't be read any more. Paste it again.";
    }
  }
  const state = await new Promise((ok) => {
    engine.on("state", function next(s) {
      if (s === "starting") return;
      engine.off("state", next);
      ok(s);
    });
  });
  return state === "ready" ? null : ""; // the bar already says what went wrong
}

// ---- first run

function openWelcome(step = "hello") {
  if (welcome && !welcome.isDestroyed()) return welcome.show();
  welcome = new BrowserWindow({
    width: 860, height: 640, resizable: false, maximizable: false, fullscreenable: false, show: false, title: "EcoGPT",
    titleBarStyle: "hidden", trafficLightPosition: { x: 18, y: 18 }, ...(MAC ? {} : { titleBarOverlay: overlayColors() }),
    backgroundColor: nativeTheme.shouldUseDarkColors ? "#212121" : "#fbfcfd", webPreferences: local,
  });
  welcome.loadFile(page("welcome"), { hash: step });
  welcome.once("ready-to-show", () => welcome.show());
}

const permissions = () => ({
  screen: systemPreferences.getMediaAccessStatus("screen") === "granted",
  control: systemPreferences.isTrustedAccessibilityClient(false),
  voice: systemPreferences.getMediaAccessStatus("microphone") === "granted",
});

const PANE = "x-apple.systempreferences:com.apple.preference.security?Privacy_";
const grant = {
  // Asking for a picture first is what puts EcoGPT on the list.
  screen: async () => (await desktopCapturer.getSources({ types: ["screen"] }).catch(() => {}), shell.openExternal(`${PANE}ScreenCapture`)),
  control: () => systemPreferences.isTrustedAccessibilityClient(true),
  voice: async () => (await systemPreferences.askForMediaAccess("microphone")) || shell.openExternal(`${PANE}Microphone`),
};

// ---- what the pages may ask for

function wirePages() {
  const from = (win) => (e) => win() && !win().isDestroyed() && e.sender === win().webContents;
  const on = (name, who, f) => ipcMain.on(`eco:${name}`, (e, data) => from(who)(e) && f(data));
  const answer = (name, who, f) => ipcMain.handle(`eco:${name}`, (e, data) => (from(who)(e) ? f(data) : undefined));
  const theBar = () => bar;
  const theWelcome = () => welcome;
  const theMain = () => main;

  on("over", theBar, mouse);
  on("tall", theBar, (tall) => process.platform === "linux" && bar.setShape([{ x: 0, y: 0, width: BAR.width, height: tall ? BAR.height : 104 }]));
  on("hidden", theBar, () => (bar.hide(), sky.hide(), engine.stop()));
  on("stop", theBar, () => (asked++, engine.halt(), tell(sky, "rest")));
  on("confirm", theBar, ({ confirm_id, approved }) => (engine.send("confirm.reply", { confirm_id, approved: approved === true }), bar.blur()));
  on("audio", theBar, (pcm) => engine.audio(pcm));
  answer("audio-end", theBar, () => (bar.blur(), engine.send("input.audio.end")));
  answer("ready", theBar, ready);
  answer("ask", theBar, async (text) => {
    if (!settings.data.model) return openWelcome("model"), "Choose what powers Paraglide first.";
    const mine = ++asked;
    const problem = await ready();
    if (mine !== asked) return null; // stopped while it was starting
    if (problem !== null) return problem;
    if (!engine.ask(String(text).slice(0, 4000))) return "Paraglide is still busy with the last thing.";
    bar.blur(); // what Paraglide types goes to the app underneath
    return null;
  });

  on("go", theMain, (way) => site.webContents.navigationHistory[way === "back" ? "goBack" : "goForward"]());
  on("retry", theMain, () => site.webContents.loadURL(HOME));
  on("paraglide", theMain, toggle);
  on("try", theWelcome, toggle);
  answer("facts", theWelcome, () => ({
    shortcut: shortcut && nameOf(shortcut),
    model: settings.data.model,
    models: Object.fromEntries(Object.entries(MODELS).map(([id, m]) => [id, { name: m.name, voice: Boolean(m.stt) && MAC, key: !m.env || Boolean(settings.data.keys?.[id]) }])),
    acts: MAC,
    permissions: MAC ? permissions() : null,
  }));
  answer("model", theWelcome, ({ model, key }) => {
    const problem = settings.setModel(model, key);
    if (!problem) engine.stop(), setUpBar();
    return problem;
  });
  answer("grant", theWelcome, (what) => MAC && Object.hasOwn(grant, what) && grant[what]());
  on("finish", theWelcome, () => {
    settings.save({ welcomed: true });
    openMain();
    welcome.close();
  });
}

function makeMenus() {
  const paraglide = [
    { label: "Open Paraglide", accelerator: shortcut ?? undefined, registerAccelerator: false, click: toggle },
    { label: "Paraglide Settings…", click: () => openWelcome("model") },
  ];
  Menu.setApplicationMenu(Menu.buildFromTemplate([
    ...(MAC ? [{ role: "appMenu" }] : []),
    { label: "File", submenu: [{ label: "New Chat", accelerator: "CmdOrCtrl+N", click: () => (openMain(), site.webContents.loadURL(HOME)) }, { type: "separator" }, { role: MAC ? "close" : "quit" }] },
    { role: "editMenu" },
    { label: "View", submenu: [{ label: "Reload", accelerator: "CmdOrCtrl+R", click: () => site?.webContents.reload() }, { role: "togglefullscreen" }] },
    { label: "Paraglide", submenu: paraglide },
    { role: "windowMenu" },
  ]));
  tray = new Tray(nativeImage.createFromPath(join(ROOT, "packaging/tray.png")));
  tray.setToolTip("EcoGPT");
  tray.setContextMenu(Menu.buildFromTemplate([{ label: "Open EcoGPT", click: openMain }, ...paraglide, { type: "separator" }, { role: "quit" }]));
}

app.whenReady().then(() => {
  settings = new Settings(join(app.getPath("userData"), "settings.json"));
  engine = new Engine(locate(process.resourcesPath, existsSync(join(ROOT, "../src/paraglide")) ? resolve(ROOT, "..") : ROOT));
  shortcut = SHORTCUTS.find((keys) => globalShortcut.register(keys, toggle)) ?? null;
  // The local pages ask for one thing only: the bar's microphone.
  session.defaultSession.setPermissionRequestHandler((c, permission, done) => done(permission === "media" && c === bar?.webContents));
  wireEngine();
  wirePages();
  makeOverlays();
  makeMenus();
  nativeTheme.on("updated", () => !MAC && main && !main.isDestroyed() && main.setTitleBarOverlay(overlayColors()));
  if (settings.data.welcomed) openMain();
  else openWelcome();
});

app.on("second-instance", () => (settings.data.welcomed ? openMain() : openWelcome()));
app.on("activate", () => (settings.data.welcomed ? openMain() : openWelcome()));
// Paraglide stays a shortcut away when the window is closed; Quit quits.
app.on("window-all-closed", () => {});
app.on("before-quit", () => (quitting = true));
app.on("will-quit", () => {
  globalShortcut.unregisterAll();
  engine?.stop();
});
