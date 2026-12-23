import assert from "node:assert/strict";
import test from "node:test";
import { UNCONFIRMED, describe, isClick, isEcho, order, question, trouble, unfinished } from "../ui/words.js";

globalThis.matchMedia = () => ({ matches: false });
const { Spring } = await import("../ui/motion.js");
const { duration, flight } = await import("../ui/flight.js");

test("commands read as plain words", () => {
  const said = { 'open "Calendar"': "Opening Calendar", "press cmd+t": "Pressing Cmd T", "press #4": "Clicking", "scroll 10 20 down 3": "Scrolling down", 'type "secret"': "Typing", "unheard of": "Working" };
  for (const [line, words] of Object.entries(said)) assert.equal(describe(line), words);
  assert.ok(isClick("press #4") && isClick("click 1 2") && !isClick("press return"));
  assert.equal(describe('press "Save as"'), "Pressing Save as");
  assert.equal(describe('fill "Search" "lofi"'), "Typing");
});

// The forms safety/gate.py and server/dispatch.py send as `summary`.
test("every question on the confirm card is a plain sentence", () => {
  const long = "a".repeat(80);
  for (const [summary, says] of [
    // a control from the table
    ['press #7 (button "Send")', 'Press "Send"'],
    ["press #7 (button)", "Press a button"],
    ["press #7 (element)", "Press a control"],
    ['press #7 (button in "Message actions")', 'Press a button in "Message actions"'],
    ['press #2 (button "OK" in dialog "Delete \\"Report 12\\"? This cannot be undone.")', `Press "OK" in "Delete 'Report 12'? This cannot be undone."`],
    ["press #7", "Press a control with no name"],
    // names with quotes, brackets and line breaks, and one the brain cut
    ['press #7 (button "Say \\"hi\\" (loud)")', `Press "Say 'hi' (loud)"`],
    ['press #7 (button "Delete (3)") (held: cmd, shift)', 'Press "Delete (3)", with Cmd Shift held down'],
    ['press #7 (button "Pay\\nnow")', 'Press "Pay now"'],
    [`press #7 (button "${long}")`, `Press "${long}…"`],
    // by name
    ['press "Send"', 'Press "Send"'],
    ['fill "To" "sam@example.com"', 'Type "sam@example.com" into "To"'],
    // the mouse
    ['click 812 640 (button "Send")', 'Click "Send"'],
    ["click 812 640", "Click where the cursor is"],
    ['click 812 640 right (link "Delete")', 'Right-click "Delete"'],
    ["rightclick 812 640", "Right-click where the cursor is"],
    ["click 812 640 x2", "Double-click where the cursor is"],
    ['double 812 640 (image "Report (final).pdf")', 'Double-click "Report (final).pdf"'],
    ["drag 1 2 3 4", "Drag from one place to another"],
    ["hold mouse left", "Hold the mouse button down"],
    // typing
    ['type #3 "Friday at two" (textfield "To")', 'Type "Friday at two" into "To"'],
    ['type #3 "hi" (textarea)', 'Type "hi" into a text box'],
    ['type "Pay the invoice now"', 'Type "Pay the invoice now"'],
    ['type "rm (all)\\n"', 'Type "rm (all) ↵ "'],
    // keys, and what has the keyboard
    ["press cmd+delete", "Press Cmd Delete"],
    ['press space (button "Delete selected")', 'Press Space on "Delete selected"'],
    ['press return (the focused element is textarea "Message", where Return may send)', 'Press Return on "Message", which may send it'],
    ["press return (the focused element is unknown)", "Press Return, without knowing what it lands on"],
    ['open "https://example.com/pay"', 'Open "https://example.com/pay"'],
    // nothing it can't read is left out
    ["press return (send the message)", "Press return (send the message)"],
    ["frobnicate 1 2", "Frobnicate 1 2"],
    ['tell "Mail" to send (first outgoing message whose subject is "Re: Friday?") [to "sam@example.com", "bo@example.com"]', 'Send the email "Re: Friday?" to sam@example.com, bo@example.com'],
    ['tell "Mail" to send (first outgoing message whose subject is "Re: Friday?")', 'Send the email "Re: Friday?"'],
    ['tell "Notes" to delete note 1', 'Tell "Notes" to delete note 1'],
    ['tell "Messages" to send "hi [to me]" to buddy "Sam"', 'Tell "Messages" to send "hi [to me]" to buddy "Sam"'],
  ]) assert.equal(question(summary), says);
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
  const reminded = "I'll remind you tomorrow at 9 to call the florist.";
  assert.ok(isEcho("tomorrow at nine to call the florist", reminded), "one word misheard");
  assert.ok(!isEcho("The dentist, not the florist.", reminded));
  assert.ok(!isEcho("Leave out the photo shoot", "Both are in: the fitting tomorrow at 5 and the photo shoot on Saturday."));
  assert.ok(!isEcho("The orchids at 11.", "Two reminders for tomorrow: the plumber at 9 and the orchids at 10."));
  const mails = "Three from Diego: the boiler technician comes tomorrow, and the newest is about the rent.";
  assert.ok(!isEcho("And the one about the boiler?", mails));
});

test("nobody ends a request on \"and\"", () => {
  for (const said of ["Open my mail and", "find a flight to", "write it, um", "first the notes,", "open my mail and."]) assert.ok(unfinished(said), said);
  for (const said of ["Open my mail", "find a flight to Rome", "what is this?", "turn on the island", "log in", "turn it on", "what is it for", "mach das Licht an"]) assert.ok(!unfinished(said), said);
});

test("what went wrong reads as words, not as code", () => {
  assert.equal(trouble.failed("Task ended without verification: model said done but step_done p=0.20 < 0.5"), UNCONFIRMED);
  assert.match(trouble.failed("Stopped after 80 turns without finishing"), /smaller piece/);
  assert.equal(trouble.failed("Model call failed (sonnet): 402 out of credits"), "Model call failed (sonnet): 402 out of credits", "a reason is kept");
  assert.match(trouble.failed(undefined), /Try again/);
  for (const line of ["ModuleNotFoundError: No module named 'x'", "[ 1.20] planner: step_done p=0.50 (local, 0 ms)", '  File "a.py", line 1', undefined]) assert.match(trouble.crashed(line), /Ask again/, line);
  assert.equal(trouble.crashed("[ 0.31] error: no display to show"), "Paraglide stopped. No display to show");
});
