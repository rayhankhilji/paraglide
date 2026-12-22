import assert from "node:assert/strict";
import { createServer } from "node:http";
import { test } from "node:test";
import { clientArgs } from "../main/engine.js";
import { usable } from "../main/settings.js";

test("always allow and the background reach the Mac client", () => {
  const args = clientArgs("ws://x", { mode: "background", confirmations: false }, "", true);
  assert.equal(args[args.indexOf("--confirmations") + 1], "off");
  assert.equal(args[args.indexOf("--mode") + 1], "background");
  assert.ok(!clientArgs("ws://x", { mode: "drive" }, "", true).includes("--confirmations"));
});

test("using the computer does not end a task that was handed over", () => {
  const args = clientArgs("ws://x", { mode: "drive" }, "", true);
  assert.equal(args[args.indexOf("--interrupt-on-input") + 1], "no");
});

test("the newest model the key can use", async (t) => {
  const server = createServer((_q, r) => r.end(JSON.stringify({ data: [{ id: "small-5-20260101" }, { id: "big-4" }] })));
  await new Promise((ok) => server.listen(0, "127.0.0.1", ok));
  t.after(() => server.close());
  const company = { check: `http://127.0.0.1:${server.address().port}`, headers: () => ({}) };
  assert.equal(await usable(company, ["small-6", "small-5"], "k"), "small-5");
  assert.equal(await usable(company, ["big-6"], "k"), null);
});
