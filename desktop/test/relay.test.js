import assert from "node:assert/strict";
import { once } from "node:events";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { test } from "node:test";
import { WebSocket } from "ws";
import { Engine, locate } from "../main/engine.js";
import { toDesktop } from "../main/relay.js";

test("a frame pixel lands on the right display", () => {
  const displays = [{ id: 1, width_pt: 1512, height_pt: 982, origin: [0, 0] }, { id: 2, width_pt: 1920, height_pt: 1080, origin: [1512, 0] }];
  const frame = { width: 1280, height: 720, display: 2 };
  assert.deepEqual(toDesktop({ x: 640, y: 360 }, frame, displays), { x: 2472, y: 540 });
  assert.deepEqual(toDesktop({ x: 0, y: 0 }, { ...frame, region: [100, 50, 640, 360] }, displays), { x: 100, y: 50 });
  assert.equal(toDesktop({ x: 1, y: 1 }, undefined, displays), null);
});

const paths = locate("", resolve(import.meta.dirname, "../.."));
const built = paths.python && paths.client && process.platform === "linux";

test("the real brain and client run a task through the relay", { skip: !built && "engine not built", timeout: 40_000 }, async (t) => {
  process.env.HOME = mkdtempSync(join(tmpdir(), "eco-"));
  const engine = new Engine(paths);
  t.after(() => engine.stop());
  const seen = [];
  const moves = [];
  engine.on("move", (at) => moves.push(at));
  engine.on("message", (type, data) => seen.push([type, data]));
  const ready = once(engine, "state").then(function next([s, d]) {
    return s === "ready" ? d : s === "starting" ? once(engine, "state").then(next) : assert.fail(`${s}: ${d}`);
  });
  engine.start({ provider: "fake:demo", mode: "dry-run" });
  assert.match(await ready, /^fake/);
  await assert.rejects(once(new WebSocket(engine.run.url, { origin: "https://ecogpt.com" }), "open"), "no web page gets in");
  assert.ok(engine.ask("show me a dry run"));
  while (!seen.some(([type, d]) => type === "task.updated" && d.state === "done")) await once(engine, "message");
  assert.ok(seen.some(([type]) => type === "computer.commands"));
  assert.ok(moves.length > 0, "the cursor was told where to go");
});
