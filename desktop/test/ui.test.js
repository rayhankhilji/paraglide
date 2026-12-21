import assert from "node:assert/strict";
import test from "node:test";
import { describe, isClick, question } from "../ui/words.js";

globalThis.matchMedia = () => ({ matches: false });
const { Spring } = await import("../ui/motion.js");
const { duration, flight } = await import("../ui/flight.js");

test("commands read as plain words", () => {
  const said = { 'open "Calendar"': "Opening Calendar", "press cmd+t": "Pressing Cmd T", "press #4": "Clicking", "scroll 10 20 down 3": "Scrolling down", 'type "secret"': "Typing", "unheard of": "Working" };
  for (const [line, words] of Object.entries(said)) assert.equal(describe(line), words);
  assert.ok(isClick("press #4") && isClick("click 1 2") && !isClick("press return"));
  assert.equal(question("press return (send the message)"), "Press return to send the message");
  assert.equal(question('type "hi" (text field "To")'), 'Type "hi" into text field "To"');
  assert.equal(question("click Send (button)"), "Click Send (button)");
});

test("a flight starts and lands exactly, and is never a wait", () => {
  const f = flight({ x: 10, y: 20 }, { x: 900, y: 400 });
  assert.deepEqual([f.at(0).x, f.at(0).y], [10, 20]);
  assert.deepEqual([f.at(f.length).x, f.at(f.length).y], [900, 400]);
  assert.ok(duration(0) >= 220 && duration(9999) <= 760);
});

test("a spring comes to rest on its target at any frame rate", () => {
  for (const dt of [1 / 30, 1 / 120]) {
    const s = new Spring(0);
    s.to(100);
    let n = 0;
    while (s.step(dt)) assert.ok(++n * dt < 2);
    assert.equal(s.value, 100);
  }
});
