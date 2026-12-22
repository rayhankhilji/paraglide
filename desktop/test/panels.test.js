import assert from "node:assert/strict";
import { once } from "node:events";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { WebSocket, WebSocketServer } from "ws";
import { Relay } from "../main/relay.js";
import { formula, isFormula } from "../ui/formula.js";

test("a panel's formulas count, and do nothing else", () => {
  const is = (text, v) => formula(text)(v ?? {});
  assert.equal(is("=1000*(1+5/100)^2"), 1102.5);
  assert.equal(is("=-2^2"), -4);
  assert.equal(is("=2^3^2"), 512);
  assert.equal(is("=8/4/2-1"), 0);
  assert.equal(is("=bill*(1+tip/100)/n", { bill: 184, tip: 0, n: 4 }), 46);
  assert.equal(is("=n > 3 ? min(n, 9) : round(2.345, 2)", { n: 12 }), 9);
  assert.ok(Number.isNaN(is("=nobody")) && Number.isNaN(is("=constructor")));
  for (const bad of ["=1+", "=(1", "=a.b", "=alert(1)", "=1 2", "=a[0]", "=toString()", "='x'"]) assert.throws(() => is(bad), undefined, bad);
  assert.ok(isFormula("=1") && !isFormula("1") && !isFormula(1));
});

test("panels go to the interface and never to the client", async (t) => {
  const brainEnd = new WebSocketServer({ port: 0, host: "127.0.0.1" });
  await once(brainEnd, "listening");
  const relay = new Relay({ brainUrl: `ws://127.0.0.1:${brainEnd.address().port}/`, draws: true });
  const client = new WebSocket(await relay.listen());
  t.after(() => (relay.close(), client.terminate(), brainEnd.clients.forEach((c) => c.terminate()), brainEnd.close()));
  const [brain] = await once(brainEnd, "connection");
  const got = [];
  const drawn = [];
  client.on("message", (raw) => got.push(JSON.parse(raw).type));
  relay.on("message", (type, data) => type === "sheet.update" && drawn.push(data));
  if (client.readyState !== WebSocket.OPEN) await once(client, "open");
  client.send(JSON.stringify({ type: "session.create", data: { displays: [], capabilities: ["tell"] } }));
  const [raw] = await once(brain, "message");
  assert.deepEqual(JSON.parse(raw).data.capabilities, ["tell", "draw", "sheets", "names"]);
  for (const [type, data] of [["session.created", {}], ["sheet.update", { op: "show", id: "a", title: "A" }], ["clock.report", {}]]) brain.send(JSON.stringify({ type, data }));
  while (!got.includes("clock.report")) await new Promise((ok) => setTimeout(ok, 2));
  assert.deepEqual(got, ["session.created", "clock.report"]);
  assert.deepEqual(drawn, [{ op: "show", id: "a", title: "A" }]);
  assert.ok(relay.send("sheet.event", { id: "a", kind: "closed", values: {} }));
  const [back] = await once(brain, "message");
  assert.equal(JSON.parse(back).type, "sheet.event");
});

test("no page of ours runs a script from anywhere else, or one written into it", () => {
  for (const name of ["sheets", "bar", "sky"]) {
    const html = readFileSync(join(import.meta.dirname, `../ui/${name}.html`), "utf8");
    assert.match(html, /default-src 'self'/);
    assert.doesNotMatch(html, /script-src|unsafe-eval|https?:/);
  }
  const parts = readFileSync(join(import.meta.dirname, "../ui/parts.js"), "utf8");
  assert.doesNotMatch(parts, /innerHTML|insertAdjacentHTML|\beval\b|new Function/);
});
