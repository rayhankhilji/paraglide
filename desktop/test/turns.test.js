// Whose turn it is, what is an order to the bar, and what was only our own voice.
import assert from "node:assert/strict";
import { test } from "node:test";
import { Turn, meaning, own } from "../ui/turns.js";

const LOUD = 0.2;
const run = (turn, from, ms, peak, mute) => {
  const got = [];
  for (let t = from; t < from + ms; t += 40) {
    const what = turn.hear(peak, t, mute);
    if (what) got.push([what, t]);
  }
  return got;
};

test("a whole sentence is drafted at once and over after half a second", () => {
  const turn = new Turn(true);
  run(turn, 1000, 800, LOUD);
  turn.words("Skip this song.", 1800, { settled: true });
  const got = run(turn, 1840, 900, 0.001);
  assert.equal(got[0][0], "draft");
  const over = got.find(([what]) => what === "over");
  assert.ok(over && over[1] - 1800 < 620, `over after ${over?.[1] - 1800} ms`);
});

test("it waits for words that are still to come", () => {
  const turn = new Turn(true);
  run(turn, 1000, 800, LOUD);
  turn.words("Text Ana and", 1800, { settled: false });
  assert.ok(!run(turn, 1840, 700, 0.001).some(([what]) => what === "over"));
});

test("music in the room does not keep a sentence open for ever", () => {
  const turn = new Turn(true);
  run(turn, 1000, 800, LOUD);
  turn.words("Move lunch to Friday.", 1800, { settled: false });
  assert.ok(run(turn, 1840, 3000, LOUD).some(([what]) => what === "over"));
});

test("pause is about the music when Paraglide does nothing that could be stopped", () => {
  assert.equal(meaning("Pause.", "", false, true), "words");
  assert.equal(meaning("Pause.", "", false, false), "stop");
  assert.equal(meaning("Stop.", "", false, true), "stop");
  assert.equal(meaning("Pause the music", "", false, false), "words");
});

test("its own voice in the microphone is nobody's request", () => {
  const said = "Moved lunch with Ana to Friday at one.";
  assert.equal(meaning("Lunch with Ana to Friday", said, true), null);
  assert.equal(meaning("No, Saturday please", said, true), "words");
  assert.equal(own("Moved lunch with Ana to Friday. No, Saturday please", said), "No, Saturday please");
});

test("one word over its voice counts when it is surely one, and not only listening", () => {
  const said = "Click Wallpaper in the sidebar. Tell me when you're there.";
  assert.equal(meaning("Next.", said, true, false, true), "words");
  assert.equal(meaning("Next.", said, true), null, "may still become anything");
  for (const t of ["Right.", "Wow.", "Mm.", "Wallpaper."]) assert.equal(meaning(t, said, true, false, true), null, t);
});

test("a voice is noticed before there are words, a knock and a machine are not", () => {
  const goes = (from, ms, peak, turn = new Turn(true)) => {
    const at = [];
    for (let t = from; t < from + ms; t += 40) (turn.hear(peak, t), turn.goesOn(t) && at.push(t - from));
    return at;
  };
  const voice = goes(1000, 1200, LOUD);
  assert.ok(voice[0] <= 240 && voice.length >= 3, `told at ${voice}`);
  assert.deepEqual(goes(1000, 120, LOUD), []);
  assert.ok(goes(1000, 12_000, LOUD).at(-1) < 4100);
  assert.deepEqual(goes(1000, 2000, 0.001), []);
});
