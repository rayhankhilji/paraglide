// The ear that writes down what it hears with a speech service: what it sends,
// when, and that nothing said is lost between two sentences.
import assert from "node:assert/strict";
import { test } from "node:test";
import { CloudEar, Voice } from "../main/speech.js";

const tone = (level, n = 960) => {
  const b = Buffer.alloc(n * 2);
  for (let i = 0; i < n; i++) b.writeInt16LE(Math.round(Math.sin(i / 5) * level * 32767), i * 2);
  return b;
};
const wait = (ms) => new Promise((ok) => setTimeout(ok, ms));
const answers = (texts, asked) => async (url, o) => {
  asked.push({ url, ...JSON.parse(o.body), auth: o.headers.authorization });
  return { ok: true, json: async () => ({ text: texts[Math.min(asked.length, texts.length) - 1] }) };
};

test("silence is never sent", async () => {
  const asked = [];
  const ear = new CloudEar("k", { heard: () => {}, failed: assert.fail, fetch: answers(["x"], asked) });
  for (let i = 0; i < 200; i++) ear.hear(tone(0.0005));
  await wait(5);
  assert.equal(asked.length, 0);
});

test("a sentence goes out with the names to listen for, and comes back settled", async () => {
  const asked = [];
  const got = [];
  const ear = new CloudEar("k", { heard: (...a) => got.push(a), failed: assert.fail, names: ["Zara"], models: ["m/one"], fetch: answers(["Text Zara."], asked) });
  for (let i = 0; i < 12; i++) ear.hear(tone(0.0005));
  for (let i = 0; i < 25; i++) ear.hear(tone(0.3));
  for (let i = 0; i < 12; i++) ear.hear(tone(0.0005)), await wait(1);
  await wait(5);
  assert.deepEqual(asked.at(-1).keyterms, ["Zara"]);
  assert.equal(asked.at(-1).model, "m/one");
  assert.ok(got.some(([text, , settled]) => text === "Text Zara." && settled));
});

test("the key never shows in what went wrong", async () => {
  const why = [];
  const ear = new CloudEar("sk-secret", { heard: () => {}, failed: (w) => why.push(w), models: ["m/one"], fetch: async () => ({ ok: false, status: 401 }) });
  for (let k = 0; k < 4; k++) {
    for (let i = 0; i < 25; i++) ear.hear(tone(0.3));
    for (let i = 0; i < 12; i++) ear.hear(tone(0.0005)), await wait(1);
    await wait(3);
  }
  assert.ok(why.length);
  assert.ok(!why.join().includes("sk-secret"));
});

test("a voice can be made", () => assert.ok(new Voice("k", "sarah", { rate: 1.6 })));
