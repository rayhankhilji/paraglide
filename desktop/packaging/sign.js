// Signs EcoGPT.app from the inside out: every library and program in it, the
// engine's included, then each bundle, then the app.
//   node packaging/sign.js APP                      ad hoc, hardened runtime
//   node packaging/sign.js APP --identity NAME      Developer ID, hardened runtime, timestamp
//   node packaging/sign.js APP --local SHA KEYCHAIN the local identity, for this Mac only
// The order matters: a signature covers the signatures inside it. electron-builder
// can sign too, but it also signs every .pyc file, one by one.
import { execFileSync } from "node:child_process";
import { closeSync, mkdtempSync, openSync, readFileSync, readSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { basename, dirname, extname, join, relative, resolve, sep } from "node:path";

const EXECUTABLE = 2;
const BUNDLES = new Set([".app", ".framework", ".xpc"]);

/** The Mach-O file type (2 is a program), or 0 for any other file. */
export function machoType(path) {
  const fd = openSync(path, "r");
  try {
    const b = Buffer.alloc(16);
    if (readSync(fd, b, 0, 16, 0) < 16) return 0;
    // A universal file: look at its first architecture. A Java class starts the same but counts far more.
    if (b.readUInt32BE(0) === 0xcafebabe && b.readUInt32BE(4) < 20) {
      const arch = Buffer.alloc(20);
      readSync(fd, arch, 0, 20, 8);
      if (readSync(fd, b, 0, 16, arch.readUInt32BE(8)) < 16) return 0;
    }
    return b.readUInt32LE(0) === 0xfeedfacf ? b.readUInt32LE(12) : 0;
  } finally {
    closeSync(fd);
  }
}

/** The program or library a bundle is named after: signing the bundle signs it. */
function isMain(path) {
  for (let dir = dirname(path); dir !== dirname(dir); dir = dirname(dir)) {
    if (!BUNDLES.has(extname(dir))) continue;
    if (basename(path) !== basename(dir, extname(dir))) return false;
    return /^(Contents\/MacOS|Versions\/[^/]+)$/.test(relative(dir, dirname(path)).split(sep).join("/"));
  }
  return false;
}

/** Everything to sign in the app, innermost first, in groups that don't contain each other. */
export function signingOrder(app) {
  const depths = new Map();
  const add = (path, kind) => {
    const depth = relative(app, path).split(sep).length;
    depths.set(depth, [...(depths.get(depth) ?? []), { path, kind }]);
  };
  const walk = (dir) => {
    for (const entry of readdirSync(dir, { withFileTypes: true })) {
      const path = join(dir, entry.name);
      if (entry.isDirectory()) {
        walk(path);
        if (BUNDLES.has(extname(path))) add(path, extname(path) === ".framework" ? "library" : "app");
      } else if (entry.isFile()) {
        const type = machoType(path);
        if (type && !isMain(path)) add(path, type === EXECUTABLE ? "program" : "library");
      }
    }
  };
  walk(app);
  return [...[...depths.keys()].sort((a, b) => b - a).map((d) => depths.get(d)), [{ path: app, kind: "app" }]];
}

/** The codesign arguments for one item, without its path. `ents`: kind to entitlements file. */
export function codesignArgs({ path, kind }, how, ents) {
  const args = ["--force"];
  if (how.local) args.push("--keychain", how.local.keychain, "--sign", how.local.sha);
  else {
    args.push("--options", "runtime", ...(how.identity ? ["--timestamp", "--sign", how.identity] : ["--sign", "-"]));
    if (ents[kind]) args.push("--entitlements", ents[kind]);
  }
  // One fixed name, which macOS ties the permissions to.
  if (basename(path) === "paraglide-client") args.push("--identifier", "com.ecogpt.desktop.paraglide");
  return args;
}

/** An ad hoc signature has no team, so nothing would be allowed to load a
 * library: turn that check off, for ad hoc builds only. */
export function entitlements(plist, adhoc) {
  if (!adhoc) return plist;
  return plist.replace("</dict>", "  <key>com.apple.security.cs.disable-library-validation</key><true/>\n</dict>");
}

const EMPTY = '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n<plist version="1.0"><dict>\n</dict></plist>\n';

export function sign(app, how, run = (args) => execFileSync("codesign", args, { stdio: ["ignore", "inherit", "pipe"] })) {
  const adhoc = !how.identity && !how.local;
  const work = mkdtempSync(join(tmpdir(), "ecogpt-sign-"));
  try {
    const file = (name, text) => (writeFileSync(join(work, name), text), join(work, name));
    const ents = { app: file("app.plist", entitlements(readFileSync(join(import.meta.dirname, "entitlements.mac.plist"), "utf8"), adhoc)) };
    if (adhoc) ents.program = file("program.plist", entitlements(EMPTY, true));
    let count = 0;
    for (const group of signingOrder(app)) {
      const same = new Map();
      for (const item of group) {
        const args = codesignArgs(item, how, ents);
        const key = args.join("\0");
        same.set(key, { args, paths: [...(same.get(key)?.paths ?? []), item.path] });
      }
      for (const { args, paths } of same.values()) {
        for (let i = 0; i < paths.length; i += 50) run([...args, ...paths.slice(i, i + 50)]);
        count += paths.length;
      }
    }
    return count;
  } finally {
    rmSync(work, { recursive: true });
  }
}

if (process.argv[1] === import.meta.filename) {
  const [app, flag, a, b] = process.argv.slice(2);
  if (!app || (flag && !a) || (flag && flag !== "--identity" && !(flag === "--local" && b))) {
    console.error("usage: node packaging/sign.js APP [--identity NAME | --local SHA KEYCHAIN]");
    process.exit(2);
  }
  const how = flag === "--identity" ? { identity: a } : flag === "--local" ? { local: { sha: a, keychain: b } } : {};
  try {
    console.log(`Signed ${sign(resolve(app), how)} parts of ${basename(app)} (${how.identity ? "Developer ID" : how.local ? "local identity" : "ad hoc"}).`);
  } catch (e) {
    console.error(`${e.stderr ?? ""}${e.stderr ? "codesign failed." : e.message}`);
    process.exit(1);
  }
}
