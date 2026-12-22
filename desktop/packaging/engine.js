// Puts what Paraglide runs on into engine/: its own Python with the brain,
// and this system's client. Needs uv, and the client already built.
import { execFileSync } from "node:child_process";
import { cpSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { basename, join, resolve } from "node:path";
import { locate } from "../main/engine.js";

const PYTHON = "3.12";
// What the brain never uses: other programs' windows, tests, headers, installers.
const UNUSED = ["test", "idlelib", "tkinter", "turtledemo", "ensurepip", "lib2to3", "pydoc_data", /^config-/];
const UNUSED_LIBS = [/^(lib)?(tcl|tk|itcl|thread|tdbc)\d/, "pkgconfig"];

const desktop = resolve(import.meta.dirname, "..");
const repo = resolve(desktop, "..");
const out = join(desktop, "engine");
const run = (...args) => execFileSync("uv", args, { stdio: "inherit" });
const list = (dir) => { try { return readdirSync(dir); } catch { return []; } };
const drop = (dir, names) => {
  for (const n of list(dir)) if (names.some((u) => (u instanceof RegExp ? u.test(n) : u === n))) rmSync(join(dir, n), { recursive: true, force: true });
};

const { client } = locate(out, repo);
if (!client) throw new Error("Build the client first: make app on macOS, cargo build --release --manifest-path clients/Cargo.toml elsewhere.");

rmSync(out, { recursive: true, force: true });
mkdirSync(out);
const work = join(out, "work");
const download = join(work, "python");
run("python", "install", PYTHON, "--install-dir", download, "--no-bin");
const [name] = readdirSync(download).filter((n) => n.startsWith("cpython-") && n.split(".").length > 2);
const home = join(out, "python");
cpSync(join(download, name), home, { recursive: true, verbatimSymlinks: true });
const win = process.platform === "win32";
const python = join(home, win ? "python.exe" : "bin/python3");

// From a clean copy: a build/ left in this checkout could bring old modules along.
const project = join(work, "project");
mkdirSync(project);
for (const n of ["pyproject.toml", "README.md", "LICENSE"]) cpSync(join(repo, n), join(project, n));
cpSync(join(repo, "src"), join(project, "src"), { recursive: true, filter: (p) => !/__pycache__|\.egg-info/.test(p) });
run("pip", "install", "--python", python, "--break-system-packages", project);

const [stdlib, site] = execFileSync(python, ["-c", "import sysconfig as s; print(s.get_path('stdlib')); print(s.get_path('purelib'))"], { encoding: "utf8" }).trim().split(/\r?\n/);
drop(stdlib, UNUSED);
drop(join(stdlib, "lib-dynload"), [/^_tkinter/]);
drop(join(home, "lib"), UNUSED_LIBS);
drop(home, ["include", "share"]);
drop(site, [/^pip($|-)/]);
// Commands that name this computer's folders. The app starts the brain itself.
if (win) drop(home, ["Scripts"]);
else drop(join(home, "bin"), [/^(?!python3(\.\d+)?$)/]);
for (const n of list(site).filter((n) => n.endsWith(".dist-info"))) rmSync(join(site, n, "direct_url.json"), { force: true });
for (const n of list(stdlib).filter((n) => n.startsWith("_sysconfigdata"))) {
  const file = join(stdlib, n);
  writeFileSync(file, readFileSync(file, "utf8").replaceAll(join(download, name), "/python"));
}

// All of it compiled ahead, whatever happens to the files' dates on the way:
// a signed app must not change, and starting must not wait. The compiled files
// name themselves from /python, not from this computer's folders.
execFileSync(python, ["-B", "-m", "compileall", "-f", "-q", "-j", "0", "--invalidation-mode", "unchecked-hash", "-s", home, "-p", "/python", stdlib], { stdio: "inherit" });
rmSync(work, { recursive: true });
cpSync(client, join(out, basename(client)));
