import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { clientArgs } from "../main/engine.js";
import { MODELS, Settings, usable } from "../main/settings.js";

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

const sealed = { isEncryptionAvailable: () => true, encryptString: (s) => Buffer.from(s), decryptString: (b) => b.toString() };
const file = (data) => {
  const path = join(mkdtempSync(join(tmpdir(), "eco-")), "settings.json");
  if (data) writeFileSync(path, JSON.stringify(data));
  return path;
};
/** A company whose list has only these models. */
const lists = (t, ids, status = 200) => t.mock.method(globalThis, "fetch", async () => Response.json({ data: ids.map((id) => ({ id })) }, { status }));

test("a new install is balanced; a speed already chosen stays", () => {
  assert.equal(new Settings(file(), sealed).get("speed"), "balanced");
  for (const speed of ["fast", "smart"]) assert.equal(new Settings(file({ speed }), sealed).get("speed"), speed);
});

test("a key gets the best model it can use, and never an error for it", async (t) => {
  const { balanced: [newest, older], fast: [small] } = MODELS.openrouter.models;
  for (const [has, speed, uses] of [[[small, older, newest], "balanced", newest], [[small, older], "balanced", older], [[small], "fast", small]]) {
    lists(t, has);
    const path = file();
    assert.equal(await new Settings(path, sealed).setModel("openrouter", " sk-or-1 "), undefined);
    const { data } = new Settings(path, sealed);
    assert.deepEqual([data.speed, data.uses], [speed, uses]);
    assert.ok(!readFileSync(path, "utf8").includes("sk-or-1"), "the key is sealed");
    t.mock.restoreAll();
  }
});

test("a thorough setting steps down one at a time", async (t) => {
  const { balanced: [newest], fast: [small] } = MODELS.openrouter.models;
  lists(t, [small, newest]);
  const settings = new Settings(file({ speed: "smart" }), sealed);
  assert.equal(await settings.setModel("openrouter", "sk-or-1"), undefined);
  assert.equal(settings.get("speed"), "balanced");
  assert.match(await settings.setSpeed("smart"), /can't use/, "asked for by hand, it says why");
});

test("a wrong key is refused and nothing is saved; being offline is not the key's fault", async (t) => {
  lists(t, [], 401);
  const settings = new Settings(file(), sealed);
  assert.match(await settings.setModel("openrouter", "sk-or-wrong"), /didn't accept that key/);
  assert.equal(settings.model, undefined);
  t.mock.restoreAll();
  t.mock.method(globalThis, "fetch", async () => { throw new Error("offline"); });
  assert.equal(await settings.setModel("openrouter", "sk-or-1"), undefined);
  assert.deepEqual([settings.get("speed"), settings.uses], ["balanced", MODELS.openrouter.models.balanced.at(-1)]);
});

test("the detailed log is off for a new install and stays on for one that had it", async (t) => {
  lists(t, MODELS.openrouter.models.balanced);
  const fresh = file();
  const settings = new Settings(fresh, sealed);
  assert.equal(settings.get("record"), false);
  await settings.setModel("openrouter", "sk-or-1");
  assert.equal(new Settings(fresh, sealed).get("record"), false, "also after the next start");

  const old = file({ model: "openrouter", speed: "fast" });
  assert.equal(new Settings(old, sealed).get("record"), true);
  assert.equal(JSON.parse(readFileSync(old, "utf8")).record, true, "written down");
  assert.equal(new Settings(file({ model: "openrouter", record: false }), sealed).get("record"), false);
  assert.equal(new Settings(file({ step: "model" }), sealed).get("record"), false, "never got as far as a model");
});

test("only Fast lets the quick model plan; it always judges who was meant", () => {
  const plans = (speed) => new Settings(file({ model: "openrouter", speed }), sealed).engineOptions();
  assert.match(plans("fast").direct, /qwen/);
  for (const speed of ["balanced", "smart"]) assert.match(plans(speed).direct, /sonnet/);
  assert.match(plans("balanced").judge, /qwen/);
});
