import assert from "node:assert/strict";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { Regular, due } from "../main/regular.js";

const at = (h, m = 0, day = 23) => new Date(2026, 11, day, h, m); // the 23rd is a Wednesday
const brief = { id: "s1", at: "08:00", days: ["mon", "tue", "wed", "thu", "fri"], do: "Read me my day" };

test("what is due at a time", () => {
  assert.deepEqual(due([brief], {}, at(7, 59)), []);
  assert.deepEqual(due([brief], {}, at(8)), [brief]);
  assert.deepEqual(due([brief], {}, at(8, 29)), [brief], "the computer slept");
  assert.deepEqual(due([brief], {}, at(8, 31)), [], "too late to be of use");
  assert.deepEqual(due([brief], {}, at(8, 0, 26)), [], "Saturday");
  assert.deepEqual(due([{ ...brief, since: "2026-12-23T08:05:00" }], {}, at(8, 6)), [], "asked for after its time");
  const once = { id: "s2", at: "17:00", day: "2026-12-23", say: "Call Ana" };
  assert.deepEqual(due([once], {}, at(17)), [once]);
  assert.deepEqual(due([once], {}, at(17, 0, 24)), []);
});

test("each runs once a day, and waits while there is no room for it", () => {
  const file = join(mkdtempSync(join(tmpdir(), "regular-")), "regular.json");
  writeFileSync(file, JSON.stringify([brief, { ...brief, id: "s2", say: "Bins" }]));
  let now = at(8);
  let busy = true;
  const ran = [];
  const make = () => new Regular(file, (r) => !busy && ran.push(r.id), () => now);
  const r = make();
  r.tick();
  assert.deepEqual(ran, []);
  busy = false;
  r.tick(), r.tick(), r.tick();
  assert.deepEqual(ran, ["s1", "s2"]);
  make().tick(); // the app was opened again
  assert.deepEqual(ran, ["s1", "s2"]);
  now = at(8, 1, 24);
  r.tick();
  assert.deepEqual(ran, ["s1", "s2", "s1"]);
});
