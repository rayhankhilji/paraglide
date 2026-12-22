import assert from "node:assert/strict";
import test from "node:test";
import { describe, isClick, isEcho, order, question, unfinished } from "../ui/words.js";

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
  assert.ok(duration(0) >= 90 && duration(9999) <= 180);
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

test("a few spoken words are for the bar, the rest for the model", () => {
  for (const [text, means] of [["Stop.", "stop"], ["hold on", "stop"], ["Goodbye!", "leave"], ["That's all, thanks", "leave"], ["Yes, go ahead", "yes"], ["No.", "no"]]) assert.equal(order(text), means, text);
  for (const text of ["stop the music", "cancel my subscription", "yes and then open Mail", "say goodbye to Sam"]) assert.equal(order(text), null, text);
});

test("its own voice in the microphone is not a request", () => {
  const spoken = "It's the blue button at the top right.";
  assert.ok(isEcho("the blue button at the top", spoken));
  assert.ok(!isEcho("no I meant the other one", spoken));
});

test("nobody ends a request on \"and\"", () => {
  for (const said of ["Open my mail and", "find a flight to", "write it, um", "first the notes,", "open my mail and."]) assert.ok(unfinished(said), said);
  for (const said of ["Open my mail", "find a flight to Rome", "what is this?", "turn on the island", "log in", "turn it on", "what is it for", "mach das Licht an"]) assert.ok(!unfinished(said), said);
});
