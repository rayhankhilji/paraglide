import assert from "node:assert/strict";
import { once } from "node:events";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { test } from "node:test";
import { WebSocket, WebSocketServer } from "ws";
import { Engine, locate } from "../main/engine.js";
import { Relay, toDesktop } from "../main/relay.js";

test("a frame pixel lands on the right display", () => {
  const displays = [{ id: 1, width_pt: 1512, height_pt: 982, origin: [0, 0] }, { id: 2, width_pt: 1920, height_pt: 1080, origin: [1512, 0] }];
  const frame = { width: 1280, height: 720, display: 2 };
  assert.deepEqual(toDesktop({ x: 640, y: 360 }, frame, displays), { x: 2472, y: 540 });
  assert.deepEqual(toDesktop({ x: 0, y: 0 }, { ...frame, region: [100, 50, 640, 360] }, displays), { x: 100, y: 50 });
  assert.equal(toDesktop({ x: 1, y: 1 }, undefined, displays), null);
});

const paths = locate("", resolve(import.meta.dirname, "../.."));
const built = paths.python && paths.client && process.platform === "linux" && (process.env.DISPLAY || process.env.WAYLAND_DISPLAY);

test("the real brain and client run a task, rest, and wake at once", { skip: !built && "needs the engine built, on Linux, with a display", timeout: 40_000 }, async (t) => {
  process.env.HOME = mkdtempSync(join(tmpdir(), "eco-"));
  const engine = new Engine(paths);
  t.after(() => engine.stop());
  const seen = [];
  const moves = [];
  engine.on("move", (at) => moves.push(at));
  engine.on("message", (type, data) => (assert.notEqual(type, "error", data.message), seen.push([type, data])));
  const options = { provider: "fake:demo", mode: "dry-run" };
  await engine.open(options);
  assert.equal(engine.state, "ready");
  await assert.rejects(once(new WebSocket(engine.run.url, { origin: "https://ecogpt.com" }), "open"), "no web page gets in");
  for (const text of ["show me a dry run", "and once more"]) {
    seen.length = 0;
    if (engine.state !== "ready") {
      const start = Date.now();
      await engine.open(options);
      assert.ok(Date.now() - start < 1000, "the brain stayed warm");
    }
    assert.ok(engine.ask(text));
    while (!seen.some(([type, d]) => type === "task.updated" && d.state === "done")) await once(engine, "message");
    assert.ok(seen.some(([type]) => type === "computer.commands"));
    engine.rest();
    assert.equal(engine.state, "off");
  }
  assert.ok(moves.length > 0, "the cursor was told where to go");
});

test("while the user types to Paraglide its keys wait, and a stop drops them", async (t) => {
  const brainEnd = new WebSocketServer({ port: 0, host: "127.0.0.1" });
  await once(brainEnd, "listening");
  const relay = new Relay({ brainUrl: `ws://127.0.0.1:${brainEnd.address().port}/` });
  const client = new WebSocket(await relay.listen());
  t.after(() => (relay.close(), client.terminate(), brainEnd.clients.forEach((c) => c.terminate()), brainEnd.close()));
  const [brain] = await once(brainEnd, "connection");
  const got = [];
  client.on("message", (raw) => got.push(JSON.parse(raw)));
  if (client.readyState !== WebSocket.OPEN) await once(client, "open");
  const say = (type, data) => brain.send(JSON.stringify({ type, data }));
  const line = (id, text) => say("computer.commands", { cmds: [{ cmd_id: id, line: text }] });
  /** The commands that came through before a message sent now. */
  const settled = async () => {
    say("clock.report", {});
    while (!got.some((m) => m.type === "clock.report")) await new Promise((ok) => setTimeout(ok, 2));
    return got.splice(0).flatMap((m) => m.data.cmds?.map((c) => c.cmd_id) ?? []);
  };
  say("session.created", {});
  relay.hold(true);
  line("a", 'say "one moment"');
  line("b", "press return");
  assert.deepEqual(await settled(), ["a"], "words pass, keys do not");
  relay.hold(false);
  assert.deepEqual(await settled(), ["b"]);
  relay.hold(true);
  line("c", "press return");
  await settled();
  say("computer.label.updated", { label: "Paused" });
  await settled();
  relay.hold(false);
  assert.deepEqual(await settled(), [], "nothing runs after a stop");

  relay.hold(true);
  line("d", "click 5 5");
  await settled();
  const answer = once(brain, "message");
  relay.handBack(); // the user said "no, don't"
  relay.hold(false);
  const { results } = JSON.parse((await answer)[0]).data;
  assert.deepEqual(results.map((r) => [r.cmd_id, r.ok, r.error]), [["d", false, "stale_target"]]);
  assert.deepEqual(await settled(), [], "what it was going to do before is not done after");
});

test("what is done on the computer itself is done here, and the client never hears of it", async (t) => {
  const brainEnd = new WebSocketServer({ port: 0, host: "127.0.0.1" });
  await once(brainEnd, "listening");
  const mac = async (what, value) => {
    if (what !== "volume") throw new Error("not possible");
    return `was 55, now ${value}`;
  };
  const relay = new Relay({ brainUrl: `ws://127.0.0.1:${brainEnd.address().port}/`, draws: true, mac });
  const client = new WebSocket(await relay.listen());
  t.after(() => (relay.close(), client.terminate(), brainEnd.clients.forEach((c) => c.terminate()), brainEnd.close()));
  const [brain] = await once(brainEnd, "connection");
  const brainGot = [];
  const clientGot = [];
  brain.on("message", (raw) => brainGot.push(JSON.parse(raw)));
  client.on("message", (raw) => clientGot.push(JSON.parse(raw).type));
  if (client.readyState !== WebSocket.OPEN) await once(client, "open");
  const until = async (ok) => { while (!ok()) await new Promise((r) => setTimeout(r, 2)); };

  client.send(JSON.stringify({ type: "session.create", data: { capabilities: ["tell"] } }));
  await until(() => brainGot.length);
  assert.ok(brainGot[0].data.capabilities.includes("mac"));

  brain.send(JSON.stringify({ type: "session.created", data: {} }));
  brain.send(JSON.stringify({ type: "mac.do", data: { query_id: "1", what: "volume", value: "30" } }));
  brain.send(JSON.stringify({ type: "mac.do", data: { query_id: "2", what: "lock" } }));
  await until(() => brainGot.filter((m) => m.type === "mac.result").length === 2);
  assert.deepEqual(brainGot.filter((m) => m.type === "mac.result").map((m) => m.data).sort((a, b) => a.query_id - b.query_id), [
    { query_id: "1", ok: true, text: "was 55, now 30" },
    { query_id: "2", ok: false, text: "not possible" },
  ]);
  assert.ok(!clientGot.includes("mac.do"));
});
