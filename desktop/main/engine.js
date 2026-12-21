// Starts the Paraglide brain and the platform client, and stops them again.
import { spawn } from "node:child_process";
import { randomBytes } from "node:crypto";
import { EventEmitter } from "node:events";
import { existsSync } from "node:fs";
import { createServer, connect } from "node:net";
import { dirname, join, resolve } from "node:path";
import { Relay } from "./relay.js";

const CLIENT = { darwin: "paraglide-client", linux: "paraglide-linux", win32: "paraglide-windows.exe" }[process.platform];
const START_WAIT_MS = 60_000;
const ESCAPE_SETTLES_MS = 400;

/** The brain's Python and the client: bundled, or this checkout's builds. */
export function locate(resources, checkout) {
  const first = (...paths) => paths.find(existsSync);
  const win = process.platform === "win32";
  return {
    python: first(resolve(resources, "engine/python", win ? "python.exe" : "bin/python3"),
      join(checkout, ".venv", win ? "Scripts/python.exe" : "bin/python")),
    client: first(resolve(resources, "engine", CLIENT), join(checkout, "app/.build/release", CLIENT),
      join(checkout, "app/.build/debug", CLIENT), join(checkout, "clients/target/release", CLIENT),
      join(checkout, "clients/target/debug", CLIENT)),
  };
}

// The macOS client stays connected, which listening needs; the others run
// one task and exit.
export const STAYS = process.platform === "darwin";

export function clientArgs(url, { mode, app }, text) {
  if (STAYS) {
    return ["connect", "--brain", url, "--mode", mode, ...(app ? ["--target-app", app, "--capture", "app"] : [])];
  }
  // --yes: the user agreed to the recipients in the app, before this.
  return ["--brain", url, "--mode", mode, "--text", text, "--seconds", "3600", "--yes", ...(app ? ["--private", app] : [])];
}

const freePort = () => new Promise((ok, no) => {
  const s = createServer().once("error", no).listen(0, "127.0.0.1", () => {
    const { port } = s.address();
    s.close(() => ok(port));
  });
});

const answers = (port) => new Promise((ok) => {
  const s = connect(port, "127.0.0.1", () => (s.destroy(), ok(true))).once("error", () => ok(false));
});

/** Events: state(name, detail), message(type, data), move({ x, y }), ink(drawing). */
export class Engine extends EventEmitter {
  constructor(paths) {
    super();
    this.paths = paths;
  }

  async start(options) {
    await this.stop();
    const run = (this.run = { children: [] });
    const { python, client } = this.paths;
    if (!python || !client) return this.#fail(run, "missing", !python ? "The Paraglide engine isn't installed." : "The Paraglide helper isn't installed.");
    this.emit("state", "starting");
    const port = await freePort();
    if (run !== this.run) return;
    const token = randomBytes(32).toString("hex");
    const brain = this.#spawn(run, python,
      ["-B", "-P", "-m", "paraglide.cli", "serve", "--port", String(port), "--only-named-hosted", "--app-provider", options.provider,
        // Named, or the brain keeps push to talk off.
        ...(options.stt ? ["--stt", options.stt] : [])],
      // The brain exits when its stdin closes, so it never outlives the app.
      { ...process.env, PYTHONPATH: "", PYTHONHOME: undefined, ...options.keys, PARAGLIDE_OWNER_TOKEN: token, PARAGLIDE_EXIT_WITH_APP: "1" });
    for (const until = Date.now() + START_WAIT_MS; !(await answers(port)); ) {
      if (run !== this.run) return;
      if (brain.exitCode !== null || Date.now() > until) return this.#fail(run, "failed", brain.said.at(-1));
      await new Promise((ok) => setTimeout(ok, 60));
    }
    if (run !== this.run) return;
    const relay = (run.relay = new Relay({ brainUrl: `ws://127.0.0.1:${port}/v1/session`, ownerToken: token }));
    if (STAYS) relay.on("open", (d) => this.emit("state", "ready", d.provider));
    relay.on("message", (type, data) => this.emit("message", type, data));
    relay.on("move", (at) => this.emit("move", at));
    relay.on("ink", (d) => this.emit("ink", d));
    if (STAYS) relay.on("closed", (why) => this.#fail(run, "failed", why));
    // After Escape twice the macOS client takes no more commands: use a new one.
    if (STAYS) relay.on("escaped", () => setTimeout(() => run === this.run && this.stop(), ESCAPE_SETTLES_MS));
    run.url = await relay.listen();
    if (run !== this.run) return relay.close();
    run.options = options;
    if (STAYS) this.#spawn(run, client, clientArgs(run.url, options), process.env);
    else this.emit("state", "ready", options.provider);
  }

  /** Give Paraglide a task. False when it can't take one now. */
  ask(text) {
    const run = this.run;
    if (STAYS || run?.relay?.ready) return this.send("input.text.append", { text });
    if (!run?.url || run.task) return false;
    run.task = this.#spawn(run, this.paths.client, clientArgs(run.url, run.options, text), process.env, (code) => {
      run.task = null;
      if (run === this.run && code) this.emit("message", "error", { code: "client", message: run.lastTaskSaid });
    });
    return true;
  }

  #spawn(run, command, args, env, done) {
    const child = spawn(command, args, { env, cwd: dirname(command), stdio: ["pipe", "pipe", "pipe"], windowsHide: true });
    child.said = [];
    const keep = (b) => child.said.push(...b.toString().split("\n").filter(Boolean)) > 50 && child.said.splice(0, 20);
    child.stdout.on("data", keep);
    child.stderr.on("data", keep);
    child.stdin.on("error", () => {});
    child.on("error", (e) => this.#fail(run, "failed", e.message));
    child.on("exit", (code) => {
      if (!done) return this.#fail(run, "failed", child.said.at(-1));
      run.children.splice(run.children.indexOf(child), 1);
      run.lastTaskSaid = child.said.at(-1);
      done(code);
    });
    run.children.push(child);
    return child;
  }

  #fail(run, state, detail) {
    if (run !== this.run) return;
    this.stop(state, detail);
  }

  async stop(state = "off", detail) {
    const run = this.run;
    this.run = null;
    if (!run) return;
    run.relay?.close();
    for (const c of run.children) {
      c.stdin.end();
      c.kill();
    }
    this.emit("state", state, detail);
  }

  /** Stop the task, keep the engine. */
  halt() {
    this.send("computer.input.nack", { scope: "escape", cmd_ids: [], released: [] });
    this.run?.task?.kill();
  }

  send(type, data) {
    return this.run?.relay?.send(type, data) ?? false;
  }

  audio(pcm) {
    this.run?.relay?.audio(pcm);
  }
}
