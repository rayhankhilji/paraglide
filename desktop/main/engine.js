// Runs the Paraglide brain and the platform client. The brain stays warm for
// as long as the app is open; the client, which sees the screen, runs only
// while Paraglide is on screen.
import { execFile, spawn } from "node:child_process";
import { randomBytes } from "node:crypto";
import { EventEmitter } from "node:events";
import { existsSync } from "node:fs";
import { createServer, connect } from "node:net";
import { dirname, join, resolve } from "node:path";
import { mac } from "./mac.js";
import { Relay } from "./relay.js";

const CLIENT = { darwin: "paraglide-client", linux: "paraglide-linux", win32: "paraglide-windows.exe" }[process.platform];
const START_WAIT_MS = 60_000;
const ESCAPE_SETTLES_MS = 400;
const LEAVES_MS = 1500;
// A task ends when it is done, or goes round in circles: these only catch one
// that would go on for good.
// The last one gives the check of a step time to come back: without it, words like "reply"
// in the request would have every click asked about.
const LIMITS = { PARAGLIDE_MAX_TURNS: "80", PARAGLIDE_MAX_SECONDS: "1800", PARAGLIDE_RISK_TIMEOUT_S: "8" };

/** Everything a task did, with what the model saw and wrote, in a folder on this computer. */
const recording = (dir) => (dir ? { PARAGLIDE_LOG_SESSIONS: "1", PARAGLIDE_LOG_FRAMES: "1", PARAGLIDE_RUNS_DIR: dir } : {});

/** The brain's Python and the client: bundled, or this checkout's builds. */
export function locate(resources, checkout) {
  const first = (...paths) => paths.find(existsSync);
  const win = process.platform === "win32";
  return {
    sealed: existsSync(resolve(resources, "engine/python")),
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

export function clientArgs(url, { mode, confirmations = true }, text, stays = STAYS) {
  if (stays) {
    // Our own cursor and bar must not end up in what the model sees. A task
    // is handed over: using the computer meanwhile makes it wait its turn, and
    // only the Stop button, "stop" or Escape twice end it.
    return ["connect", "--brain", url, "--mode", mode, "--host-pid", String(process.pid), "--fps", "10", "--interrupt-on-input", "no",
      ...(mode === "drive" ? ["--drive-consent"] : []), ...(confirmations ? [] : ["--confirmations", "off"])];
  }
  // --yes: the user agreed to the recipients in the app, before this.
  return ["--brain", url, "--mode", mode, "--text", text, "--seconds", "3600", "--yes"];
}

/** What macOS really lets the client do: asked by the client itself, since a
 * switch in System Settings can belong to another copy of the app. `nudge`:
 * also moves the pointer one point and back, to see that input arrives. */
export function doctor(client, nudge = false) {
  return new Promise((ok) => {
    execFile(client, ["doctor", ...(nudge ? ["--nudge"] : [])], { timeout: 5000 }, (_e, out = "") => {
      const has = (name) => out.split("\n").some((l) => l.startsWith(`ok   ${name}`));
      ok({ screen: has("Screen Recording"), control: has("Accessibility") && (!nudge || has("Pointer")) });
    });
  });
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

/** Events: state(name, detail), message(type, data), move({ x, y }), draw(drawing), voice(pcm), blocked, escaped, line(text). */
export class Engine extends EventEmitter {
  state = "off";

  constructor(paths) {
    super();
    this.paths = paths;
  }

  #say(state, detail) {
    this.state = state;
    this.emit("state", state, detail);
  }

  /** Start the brain, so the first question doesn't wait for it. */
  warm(options) {
    if (this.brain) return this.brain.up;
    const { python, client } = this.paths;
    const brain = (this.brain = { options, children: new Set() });
    if (!python || !client) return (brain.up = Promise.resolve(this.#fail(brain, "missing")));
    return (brain.up = this.#boot(brain));
  }

  async #boot(brain) {
    const { options } = brain;
    brain.port = await freePort();
    if (brain !== this.brain) return false;
    brain.token = randomBytes(32).toString("hex");
    const child = this.#spawn(brain, this.paths.python,
      ["-P", "-m", "paraglide.cli", "serve", "--port", String(brain.port), "--only-named-hosted", "--app-provider", options.provider,
        // Named, or the brain keeps these on its offline fallbacks.
        ...(options.decider ? ["--decider", options.decider] : []), ...(options.stt ? ["--stt", options.stt] : [])],
      // The brain exits when its stdin closes, so it never outlives the app.
      { ...process.env, PYTHONPATH: "", PYTHONHOME: undefined, PYTHONDONTWRITEBYTECODE: this.paths.sealed ? "1" : undefined, ...options.keys, PARAGLIDE_OWNER_TOKEN: brain.token, PARAGLIDE_CONNECT_EARLY: "1", PARAGLIDE_HEAD_START: "1", PARAGLIDE_KEEP_CONVERSATION: "1", PARAGLIDE_ASK_POINTER: "1", ...recording(options.runs), ...LIMITS, PARAGLIDE_RESCUE_PROVIDER: options.rescue, PARAGLIDE_DIRECT_PROVIDER: options.direct, PARAGLIDE_JUDGE_PROVIDER: options.judge, PARAGLIDE_REGULAR_FILE: options.regular, PARAGLIDE_EXIT_WITH_APP: "1" });
    for (const until = Date.now() + START_WAIT_MS; !(await answers(brain.port)); ) {
      if (brain !== this.brain) return false;
      if (child.exitCode !== null || Date.now() > until) return this.#fail(brain, "failed", child.said.at(-1));
      await new Promise((ok) => setTimeout(ok, 30));
    }
    return brain === this.brain;
  }

  /** Connect the client, and with it the screen. */
  async open(options) {
    if (this.run) return;
    const run = (this.run = {});
    this.#say("starting");
    if (!(await this.warm(options)) || run !== this.run) return;
    const brain = (run.brain = this.brain);
    const relay = (run.relay = new Relay({ brainUrl: `ws://127.0.0.1:${brain.port}/v1/session`, ownerToken: brain.token, draws: STAYS, mac: STAYS ? mac : null }));
    relay.hold(this.held === true);
    relay.on("message", (type, data) => this.emit("message", type, data));
    for (const name of ["move", "draw", "voice", "blocked", "escaped", "landed"]) relay.on(name, (d) => this.emit(name, d));
    if (STAYS) {
      relay.on("open", () => this.#say("ready"));
      relay.on("closed", () => run === this.run && this.rest("failed", run.client?.said.at(-1)));
      // After Escape twice the macOS client takes no more commands: use a new one.
      relay.on("escaped", () => setTimeout(() => run === this.run && this.rest(), ESCAPE_SETTLES_MS));
    }
    run.url = await relay.listen();
    if (run !== this.run) return relay.close();
    if (STAYS) run.client = this.#spawn(brain, this.paths.client, clientArgs(run.url, brain.options), process.env, () => run === this.run && this.rest("failed", run.client.said.at(-1)));
    else this.#say("ready");
  }

  /** The client again, in another mode; the brain, and what was said, stay. */
  change(options) {
    if (this.brain) this.brain.options = options;
    this.rest("starting");
  }

  /** Give Paraglide a task. False when it can't take one now. */
  ask(text) {
    const run = this.run;
    // Lines from before these words must not run after them.
    run?.relay?.handBack();
    if (STAYS || run?.relay?.ready) return this.send("input.text.append", { text, join: true });
    if (!run?.url || run.task) return false;
    run.task = this.#spawn(run.brain, this.paths.client, clientArgs(run.url, run.brain.options, text), process.env, (code) => {
      const said = run.task.said.at(-1);
      run.task = null;
      if (run === this.run && code) this.emit("message", "error", { code: "client", message: said });
    });
    return true;
  }

  /** What was said so far: the model can start on it, nothing happens yet. */
  draft(text) {
    if (STAYS) this.send("input.text.append", { text, draft: true });
  }

  #spawn(brain, command, args, env, done) {
    const child = spawn(command, args, { env, cwd: dirname(command), stdio: ["pipe", "pipe", "pipe"], windowsHide: true });
    child.said = [];
    const keep = (b) => {
      const lines = b.toString().split("\n").filter(Boolean);
      for (const l of lines) this.emit("line", l);
      if (child.said.push(...lines) > 50) child.said.splice(0, 20);
    };
    child.stdout.on("data", keep);
    child.stderr.on("data", keep);
    child.stdin.on("error", () => {});
    child.on("error", (e) => this.#fail(brain, "failed", e.message));
    child.on("exit", (code) => {
      brain.children.delete(child);
      if (done) done(code);
      else this.#fail(brain, "failed", child.said.at(-1));
    });
    brain.children.add(child);
    return child;
  }

  #fail(brain, state, detail) {
    if (brain === this.brain) this.stop(state, detail);
    return false;
  }

  /** Put the client away; the brain stays warm. */
  rest(state = "off", detail) {
    const run = this.run;
    this.run = null;
    if (!run) return;
    run.relay?.close();
    for (const c of [run.client, run.task].filter(Boolean)) {
      c.stdin.end();
      // The Mac client leaves by itself, after putting other apps back as they were.
      if (STAYS) setTimeout(() => c.kill(), LEAVES_MS).unref();
      else c.kill();
    }
    this.#say(state, detail);
  }

  stop(state = "off", detail) {
    const brain = this.brain;
    const client = this.run?.client;
    this.brain = null;
    this.rest(state, detail);
    for (const c of brain?.children ?? []) {
      if (c === client) continue;
      c.stdin.end();
      c.kill();
    }
  }

  /** The user is typing to Paraglide: its own clicks and keys wait. */
  hold(yes) {
    this.held = yes;
    this.run?.relay?.hold(yes);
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
