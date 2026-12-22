// Finds and opens apps and sites by name, with no model in between.
import { spawn } from "node:child_process";
import { readFileSync, readdirSync } from "node:fs";
import { homedir } from "node:os";
import { basename, join } from "node:path";

const plain = (s) => s.toLowerCase().normalize("NFKD").replace(/[^\p{L}\p{N}]+/gu, "");
const words = (s) => s.toLowerCase().split(/[^\p{L}\p{N}]+/u).filter(Boolean);
const list = (dir) => {
  try {
    return readdirSync(dir, { withFileTypes: true });
  } catch {
    return [];
  }
};

const FIND = {
  // One level of folders deep, never inside an app.
  darwin: () => ["/Applications", "/System/Applications", join(homedir(), "Applications"), "/System/Library/CoreServices/Applications"]
    .flatMap((dir) => list(dir).flatMap((e) => (e.name.endsWith(".app") ? [join(dir, e.name)] : e.isDirectory() ? list(join(dir, e.name)).filter((x) => x.name.endsWith(".app")).map((x) => join(dir, e.name, x.name)) : [])))
    .concat("/System/Library/CoreServices/Finder.app")
    .map((path) => ({ name: basename(path, ".app"), path })),
  linux: () => ["/usr/share/applications", join(homedir(), ".local/share/applications"), "/var/lib/flatpak/exports/share/applications", "/var/lib/snapd/desktop/applications"]
    .flatMap((dir) => list(dir).filter((e) => e.name.endsWith(".desktop")).map((e) => join(dir, e.name)))
    .flatMap((path) => {
      let entry;
      try {
        entry = readFileSync(path, "utf8").split(/^\[(?!Desktop Entry)/m)[0];
      } catch {
        return [];
      }
      const name = entry.match(/^Name=(.+)$/m)?.[1];
      return name && /^Type=Application$/m.test(entry) && !/^(NoDisplay|Hidden)=true$/m.test(entry) ? [{ name, path }] : [];
    }),
  win32: () => [process.env.ProgramData, process.env.APPDATA].filter(Boolean)
    .map((d) => join(d, "Microsoft/Windows/Start Menu/Programs"))
    .flatMap((dir) => list(dir).flatMap((e) => (e.isDirectory() ? list(join(dir, e.name)).map((x) => join(dir, e.name, x.name)) : [join(dir, e.name)])))
    .filter((p) => p.endsWith(".lnk") && !/uninstall/i.test(p)).map((path) => ({ name: basename(path, ".lnk"), path })),
};

const ALSO = { vscode: "Visual Studio Code", code: "Visual Studio Code", settings: "System Settings", systempreferences: "System Settings", iterm: "iTerm", word: "Microsoft Word", excel: "Microsoft Excel", powerpoint: "Microsoft PowerPoint", teams: "Microsoft Teams", zoom: "zoom.us", whatsapp: "WhatsApp" };
const SITES = {
  youtube: "youtube.com", gmail: "mail.google.com", google: "google.com", googledocs: "docs.google.com", googledrive: "drive.google.com", googlecalendar: "calendar.google.com", googlemaps: "maps.google.com",
  github: "github.com", twitter: "x.com", x: "x.com", reddit: "reddit.com", netflix: "netflix.com", instagram: "instagram.com", facebook: "facebook.com", linkedin: "linkedin.com",
  amazon: "amazon.com", wikipedia: "wikipedia.org", tiktok: "tiktok.com", figma: "figma.com", notion: "notion.so", spotify: "open.spotify.com", ecogpt: "ecogpt.com",
};
const SITE = /^(?:https?:\/\/)?((?:[a-z0-9-]+\.)+(?:com|org|net|io|ai|app|dev|co|edu|gov|me|tv|so|uk|de|fr|es|it|nl|ca|au|us|eu|xyz)(?:[/?#]\S*)?)$/i;

const POLITE = String.raw`(?:(?:hey|ok|okay|please|just|now|paraglide|can you|could you|would you|will you|go ahead and|i want you to|i want to|let's)[\s,]+)*`;
const OPEN = new RegExp(`^${POLITE}(?:open|launch|start|go to|switch to|bring up|pull up)(?:\\s+up)?\\s+(?:the\\s+|my\\s+)?(.+?)$`, "iu");
const TAIL = /(?:[\s,]+(?:app|application|website|for me|please|now|thanks|thank you|real quick))*[\s.!?]*$/iu;
const MORE = /\s*(?:,\s*(?:and\s+)?(?:then\s+)?|\s+and(?:\s+then)?\s+|\s+then\s+)/iu;

/** "Can you open Spotify and play jazz?" -> { name: "Spotify", more: true } */
export function wanted(text) {
  const said = text.trim().match(OPEN)?.[1];
  if (!said) return null;
  const [first, ...rest] = said.split(MORE);
  const name = first.replace(TAIL, "").trim();
  return name && name.length <= 60 ? { name, more: rest.join("").replace(TAIL, "") !== "" } : null;
}

/** How well `name` answers `query`; 0 is not at all. */
function score(name, query) {
  const n = plain(name);
  const q = plain(query);
  if (!q) return 0;
  if (n === q) return 100;
  if (n.startsWith(q)) return 80 - Math.min(20, n.length - q.length);
  const ws = words(name);
  if (ws.some((w) => w.startsWith(q))) return 55;
  if (q.length > 1 && ws.map((w) => w[0]).join("").startsWith(q)) return 45;
  return q.length > 2 && n.includes(q) ? 30 : 0;
}

export class Apps {
  constructor(found = FIND[process.platform]?.() ?? []) {
    this.all = [...new Map(found.map((a) => [a.name.toLowerCase(), a])).values()];
  }

  /** The one app or site this name means, or nothing. */
  find(name) {
    const q = plain(name);
    const exact = this.all.find((a) => plain(a.name) === q) ?? this.all.find((a) => a.name === ALSO[q]);
    if (exact) return exact;
    // "chrome" is Google Chrome, as long as nothing else could be meant.
    const close = q.length > 2 ? this.all.filter((a) => score(a.name, name) >= 55) : [];
    if (close.length === 1) return close[0];
    const site = name.match(SITE)?.[1] ?? (Object.hasOwn(SITES, q) ? SITES[q] : null);
    return site ? { name: site.replace(/\/$/, ""), url: `https://${site}` } : null;
  }

  /** What to offer while someone types. */
  search(typed, limit = 5) {
    const query = wanted(typed)?.name ?? typed.trim();
    if (!query || query.length > 40) return [];
    const hits = this.all.map((a) => ({ ...a, score: score(a.name, query) })).filter((a) => a.score > 0)
      .sort((a, b) => b.score - a.score || a.name.length - b.name.length).slice(0, limit);
    const site = query.match(SITE)?.[1];
    return site ? [{ name: site, url: `https://${site}` }, ...hits] : hits;
  }
}

/** Opens it now. `shell` is Electron's. */
export async function launch(shell, { path, url }) {
  if (url) return shell.openExternal(url);
  if (process.platform === "linux") return void spawn("gio", ["launch", path], { detached: true, stdio: "ignore" }).on("error", () => {}).unref();
  return shell.openPath(path);
}
