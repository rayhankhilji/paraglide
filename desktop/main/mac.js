// What Paraglide does on the computer itself, without looking at the screen: a
// fixed list. Nothing the model writes gets into a command: a number, on or
// off, and one path inside the home folder are all it can give.
import { execFile } from "node:child_process";
import { realpathSync, statfsSync } from "node:fs";
import { homedir } from "node:os";
import { extname, join, sep } from "node:path";
import { promisify } from "node:util";

const run = promisify(execFile);
const ran = async (file, ...args) => (await run(file, args, { timeout: 8000 })).stdout.trim();
const script = (s) => ran("/usr/bin/osascript", "-e", s).catch((e) => { throw new Error(refused(e)); });
/** macOS asks once whether EcoGPT may control System Events, and waits for the answer. */
export function refused(e) {
  if (e.killed) return "macOS did not let it through in time. If it is asking for permission, allow it and ask again";
  if (/-1743|not authori[sz]ed/i.test(e.stderr ?? e.message)) return "macOS does not allow it: System Settings > Privacy & Security > Automation, EcoGPT, System Events";
  return String(e.stderr || e.message).trim().slice(0, 200);
}

// Opening one of these runs it.
const RUNS = /^\.(?:app|command|tool|sh|bash|zsh|fish|csh|py|rb|pl|js|jar|pkg|mpkg|dmg|iso|scpt|scptd|applescript|workflow|action|terminal|term|inetloc|webloc|url|fileloc|prefpane|kext|mobileconfig|shortcut|plugin|bundle|exe|msi|bat|cmd|ps1|osax|qlgenerator|saver|service|wflow|xpc|configprofile)$/i;

/** The file, if it is one of theirs that only shows itself when opened. */
export function safePath(value, home = homedir()) {
  const names = String(value ?? "").split("/");
  if (names.length < 2 || names.some((n) => !n || n.startsWith(".")) || names[0].toLowerCase() === "library") throw new Error("that file is off limits");
  const top = realpathSync(home);
  const path = realpathSync(join(top, ...names)); // a link counts as what it leads to
  const inside = path.startsWith(top + sep) && path.slice(top.length + 1).split(sep);
  if (!inside || inside.some((n) => n.startsWith(".")) || inside[0].toLowerCase() === "library") throw new Error("that file is off limits");
  if (inside.some((n) => RUNS.test(extname(n)))) throw new Error("that would run a program: the user opens it themselves");
  return path;
}

const SOUND = "get {output volume of (get volume settings), output muted of (get volume settings)}";
const DARK = 'tell application "System Events" to tell appearance preferences to ';
const APPS = 'tell application "System Events" to get name of every application process whose background only is false';
const STAY = ["Finder", "EcoGPT", "Paraglide", "Electron"];
const onOff = (b) => (b ? "on" : "off");

export function makeMac({ electron, script: say = script, ran: sh = ran, home = homedir(), now = () => new Date() }) {
  const read = async () => (await say(SOUND)).split(", ");
  const open = async () => (await say(APPS)).split(", ").filter((n) => n && !STAY.includes(n));
  const isOn = (v) => {
    if (v !== "on" && v !== "off") throw new Error("on or off");
    return v === "on";
  };
  const DO = {
    async status() {
      const [volume, muted] = await read();
      const battery = /(\d+%);\s*([\w ]+)/.exec(await sh("/usr/bin/pmset", "-g", "batt").catch(() => ""));
      const { bavail, bsize } = statfsSync(home);
      return [
        `volume ${volume} of 100${muted === "true" ? ", muted" : ""}`,
        `dark mode ${onOff(electron.nativeTheme.shouldUseDarkColors)}`,
        battery ? `battery ${battery[1]}, ${battery[2].trim()}` : "no battery",
        `${Math.round((bavail * bsize) / 1e9)} GB free on the disk`,
        `open: ${(await open().catch(() => [])).join(", ") || "unknown"}`,
      ].join("; ");
    },
    clipboard: () => {
      // How password managers mark what they put there.
      if (electron.clipboard.has("org.nspasteboard.ConcealedType")) throw new Error("what they copied is marked secret");
      return electron.clipboard.readText().slice(0, 4000);
    },
    async volume(v) {
      if (!/^\d{1,3}$/.test(v) || Number(v) > 100) throw new Error("volume is 0 to 100");
      const [was] = await read();
      await say(`set volume output volume ${Number(v)}`);
      return was;
    },
    async mute(v) {
      const to = isOn(v);
      const [, was] = await read();
      await say(`set volume output muted ${to}`);
      return onOff(was === "true");
    },
    async dark(v) {
      const to = isOn(v);
      const was = electron.nativeTheme.shouldUseDarkColors;
      await say(`${DARK}set dark mode to ${to}`);
      return onOff(was);
    },
    /** It asks by itself when something is not saved. */
    async quit(name) {
      const app = (await open()).find((n) => n.toLowerCase() === String(name).toLowerCase());
      if (!app || /["\\]/.test(app)) throw new Error(`${name} is not open`);
      await say(`ignoring application responses\ntell application "${app}" to quit\nend ignoring`);
    },
    lock: async () => void (await sh("/usr/bin/pmset", "displaysleepnow")),
    async screenshot() {
      const t = now();
      const two = (n) => String(n).padStart(2, "0");
      const name = `Screenshot ${t.getFullYear()}-${two(t.getMonth() + 1)}-${two(t.getDate())} at ${two(t.getHours())}.${two(t.getMinutes())}.${two(t.getSeconds())}.png`;
      await sh("/usr/sbin/screencapture", "-x", join(home, "Desktop", name));
      return `${name} on the desktop`;
    },
    async open(v) {
      const problem = await electron.shell.openPath(safePath(v, home));
      if (problem) throw new Error(problem);
    },
  };
  return async (what, value) => {
    if (!Object.hasOwn(DO, what)) throw new Error("the computer has no such order");
    return (await DO[what](value)) ?? "";
  };
}

let own;
/** The one of this app. */
export async function mac(what, value) {
  own ??= makeMac({ electron: (await import("electron")).default });
  return own(what, value);
}
