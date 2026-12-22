// Puts what Paraglide runs on into engine/: its own Python with the brain,
// and this system's client. Needs uv, and the client already built.
import { execFileSync } from "node:child_process";
import { cpSync, mkdirSync, readdirSync, rmSync } from "node:fs";
import { basename, join, resolve } from "node:path";
import { locate } from "../main/engine.js";

const PYTHON = "3.12";
const desktop = resolve(import.meta.dirname, "..");
const repo = resolve(desktop, "..");
const out = join(desktop, "engine");
const run = (...args) => execFileSync("uv", args, { stdio: "inherit" });

const { client } = locate(out, repo);
if (!client) throw new Error("Build the client first: make app on macOS, cargo build --release --manifest-path clients/Cargo.toml elsewhere.");

rmSync(out, { recursive: true, force: true });
mkdirSync(out);
const download = join(out, "download");
run("python", "install", PYTHON, "--install-dir", download, "--no-bin");
const [name] = readdirSync(download).filter((n) => n.startsWith("cpython-") && n.split(".").length > 2);
cpSync(join(download, name), join(out, "python"), { recursive: true, verbatimSymlinks: true });
rmSync(download, { recursive: true });
const python = join(out, "python", process.platform === "win32" ? "python.exe" : "bin/python3");
run("pip", "install", "--python", python, "--break-system-packages", repo);
// All of it compiled ahead, whatever happens to the files' dates on the way:
// a signed app must not change, and starting must not wait.
execFileSync(python, ["-m", "compileall", "-q", "-j", "0", "--invalidation-mode", "unchecked-hash", execFileSync(python, ["-c", "import sysconfig; print(sysconfig.get_path('stdlib'))"], { encoding: "utf8" }).trim()], { stdio: "inherit" });
cpSync(client, join(out, basename(client)));
