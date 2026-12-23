// What a command line looks like to a person.
const VERBS = {
  click: "Clicking", double: "Opening", press: "Pressing a key", type: "Typing", scroll: "Scrolling", drag: "Moving it", hold: "Moving it",
  release: "Moving it", move: "Looking", inspect: "Looking closer", point: "Look here", open: "Opening", focus: "Switching apps",
  wait: "Waiting for the app", copy: "Copying", box: "Showing you", circle: "Showing you", arrow: "Showing you", highlight: "Showing you", answer: "Writing", fill: "Typing", play: "Playing", tell: "Asking the app",
};

const say = (text) => text.toLowerCase().replace(/[^\p{L}\p{N}' ]+/gu, " ").replace(/\s+/g, " ").trim();
const LEAVE = /^(?:(?:ok |okay |hey )?(?:paraglide )?(?:stop listening|good ?bye|bye(?: bye)?|go away|that's all|that is all|that'll be all|i'm done|we're done|turn off)(?: paraglide| thanks| thank you| now)?)$/;
const STOP = /^(?:(?:ok |okay |no |hey )?(?:paraglide )?(?:stop|stop it|stop that|stop talking|cancel|cancel that|wait|hold on|never ?mind|be quiet|quiet|shut up|pause)(?: paraglide| please| stop| now)?)$/;
const YES = /^(?:yes|yeah|yep|yup|sure|ok|okay|allow|allow it|do it|go ahead|yes please|yes do it|yes go ahead|send it|confirm)$/;
const NO = /^(?:no|nope|no thanks|don't|do not|don't do it|no don't|skip it|not now|deny)$/;

/** What a few spoken words mean to the bar itself: stop, leave, yes, no, or
 * nothing, and then they are for the model. */
export function order(text) {
  const t = say(text);
  return LEAVE.test(t) ? "leave" : STOP.test(t) ? "stop" : YES.test(t) ? "yes" : NO.test(t) ? "no" : null;
}

const OPEN_END = /(?:^|\s)(?:and|or|but|then|to|the|a|my|your|because|if|um+|uh+|er+)[.…]*$|,$/i;

/** More is coming: nobody ends a request on "and". Not "in", "on" or "for":
 * "log in", "turn it on" and "what is this for" are whole. */
export const unfinished = (text) => OPEN_END.test(text.trim());

/** How much of these words was spoken there one after the other, 0 to 1. */
export function repeats(heard, spoken) {
  const words = say(heard).split(" ").filter(Boolean);
  const own = say(spoken).split(" ").filter(Boolean);
  let most = 0;
  for (let at = 0; at < own.length; at++) {
    let hits = 0;
    let next = at;
    for (const w of words) {
      // A word may have been misheard or lost in between.
      const found = own.slice(next, next + 2).indexOf(w);
      if (found >= 0) hits++, (next += found + 1);
    }
    most = Math.max(most, hits);
  }
  return words.length ? most / words.length : 0;
}

/** The microphone picked up Paraglide's own voice. In its order: "the dentist,
 * not the florist" takes up its words and is the user putting it right. */
export const isEcho = (heard, spoken) => !say(heard) || repeats(heard, spoken) > 0.75;

const QUIET = new Set(["say", "done", "note", "task", "ink"]);
const verbOf = (line) => line.trim().split(/\s/, 1)[0].toLowerCase();

// "press #4" is a button; "press cmd+t" is keys.
const isButton = (line) => /^press #\d+/i.test(line.trim());
export const isClick = (line) => ["click", "double"].includes(verbOf(line)) || isButton(line);

/** Not something the user would see happen. */
export const isQuiet = (line) => QUIET.has(verbOf(line)) || /^tell "[^"]*" to (?:get|count|exists|if it is running then get)\b/.test(line);

export function describe(line) {
  if (isButton(line)) return VERBS.click;
  const verb = verbOf(line);
  // press "Save as" is a button by its name; press "cmd+k" is still keys.
  const name = line.match(/^\s*(?:press|click)\s+"([^"\\]{1,24})"\s*$/i)?.[1];
  if (name && (verb === "click" || /[A-Z ]/.test(name)) && !name.includes("+")) return `Pressing ${name}`;
  const rest = line.trim().slice(verb.length).trim().replace(/^"(.*)"$/, "$1");
  if (verb === "open" && /^[\w .-]{1,24}$/.test(rest)) return `Opening ${rest}`;
  if (verb === "tell") return `${/ to (?:get|count|exists|return)\b/.test(rest) ? "Checking" : "Telling"} ${rest.match(/^"([\w .-]{1,24})"/)?.[1] ?? "the app"}`;
  if (verb === "play") return `Playing ${rest.match(/^"([^"\\]{1,24})"/)?.[1] ?? rest}`.slice(0, 40);
  if (verb === "press" && /^[a-z0-9+]{1,24}$/i.test(rest)) return `Pressing ${rest.split("+").map((k) => k[0].toUpperCase() + k.slice(1)).join(" ")}`;
  if (verb === "scroll" && /up|down|left|right/.test(rest)) return `Scrolling ${rest.match(/up|down|left|right/)[0]}`;
  return VERBS[verb] ?? "Working";
}

// ---- what went wrong

/** Done as far as the model can tell, and not seen to be on the screen. */
export const UNCONFIRMED = "This may be done, but Paraglide couldn't confirm it on your screen. Please take a look.";
const FAILED = [
  [/^Task ended without verification/, UNCONFIRMED],
  [/^Stopped after \d+ turns? without finishing/, "This took more steps than Paraglide allows itself, so it stopped before the end. Try a smaller piece of it."],
  [/^Task exceeded its time limit/, "This took too long, so Paraglide stopped before the end. Try a smaller piece of it."],
  [/^Stopped: the same actions kept repeating/, "Paraglide kept trying the same thing and got nowhere, so it stopped. Try saying it another way."],
];
// What the engine prints when it can say what is wrong. Its last line is
// usually about the task it was on, or a line of a stack trace.
const REASON = /^(?:error|paraglide-client|speech-to-text): |^It took too long/;

export const trouble = {
  /** The brain's message, as the user should read it. Reasons it gives in words stay. */
  failed(message) {
    if (!message) return "That didn't work. Try again.";
    const known = FAILED.find(([is]) => is.test(message));
    return known ? known[1] + (message.match(/ (?:The model on this computer is too slow).*$/s)?.[0] ?? "") : message;
  },
  /** The engine is gone; `why` is the last line it printed. */
  crashed(why) {
    const line = why?.replace(/^\[[\d. ]+\] /, "").trim() ?? "";
    if (REASON.test(line)) return `Paraglide stopped. ${line.replace(/^[a-z-]+: /, "").replace(/^./, (c) => c.toUpperCase())}`.slice(0, 280);
    return "Paraglide stopped unexpectedly. Ask again and it starts afresh. The Paraglide menu has the log, under Show Log.";
  },
};

// ---- the question on the confirm card
//
// The brain sends the line it wants to run, then in brackets what it lands
// on and which keys are down: `press #7 (button "OK" in dialog "Delete?") (held: cmd)`.
// Names and typed text come from other apps, and can hold quotes and brackets.

const SAID = String.raw`"((?:[^"\\]|\\.)*)"`;
const TARGET = new RegExp(`^([a-z]+)(?: ${SAID}| in ${SAID})?(?: in dialog ${SAID})?$`, "s");
const FOCUSED = /^the focused element is (?:(unknown)|(.+), where Return may send)$/s;
const HELD = / \(held: ([a-z0-9_, ]+)\)$/;
const NAME_CUT = 80; // the brain cuts names here
const ROLES = { textfield: "text field", textarea: "text box", searchfield: "search field", combobox: "combo box", statictext: "text", menuitem: "menu item", menubutton: "menu button",
  menubaritem: "menu", popupbutton: "pop-up menu", radiobutton: "radio button", disclosuretriangle: "arrow", element: "control" };
const SAME = { doubleclick: "double", double_click: "double", dblclick: "double", right_click: "rightclick", key: "press", hotkey: "press", keypress: "press", write: "type" };

/** In quotes, with the brain's escapes read and none left inside. */
const quoted = (escaped) => {
  const text = escaped.replace(/\\(.)/gs, (_, c) => ({ n: " ↵ ", t: " ⇥ " })[c] ?? c).replace(/"/g, "'");
  return `"${text}"`;
};
const named = (escaped) => quoted(escaped.replace(/\\[nt]/g, " ") + (escaped.replace(/\\(.)/gs, "$1").length >= NAME_CUT ? "…" : ""));
const keys = (combo) => combo.split(/[+,\s]+/).filter(Boolean).map((k) => k[0].toUpperCase() + k.slice(1)).join(" ");

/** `line (target)` apart, at the first bracket that is not inside quotes. */
function split(text) {
  if (!text.endsWith(")")) return [text];
  for (const { 0: found, index } of text.matchAll(/"(?:[^"\\]|\\.)*"| \(/gs)) {
    if (found === " (") return [text.slice(0, index), text.slice(index + 2, -1)];
  }
  return [text];
}

/** `button "OK" in dialog "Delete?"` -> `"OK" in "Delete?"`; null for anything else. */
function thing(target) {
  const [, role, name, parent, dialog] = target?.match(TARGET) ?? [];
  if (!role) return null;
  const what = ROLES[role] ?? role;
  const a = /^[aeiou]/.test(what) ? "an" : "a";
  return (name ? named(name) : `${a} ${what}${parent ? ` in ${named(parent)}` : ""}`) + (dialog ? ` in ${named(dialog)}` : "");
}

/** What a line does, given what it lands on; null when it has no plain words. */
function sentence(line, on) {
  const verb = SAME[verbOf(line)] ?? verbOf(line);
  const rest = line.trim().slice(verbOf(line).length).trim();
  const [first, second] = [...rest.matchAll(new RegExp(SAID, "gs"))].map((m) => m[1]);
  const at = on ?? "where the cursor is";
  switch (verb) {
    case "press":
      if (rest.startsWith("#")) return `Press ${on ?? "a control with no name"}`;
      if (first !== undefined) return `Press ${named(first)}`;
      return `Press ${keys(rest)}${on ? ` on ${on}` : ""}`;
    case "click": case "rightclick": case "double": {
      const how = verb === "double" || /\bx2\b/i.test(rest) ? "Double-click" : /\bx3\b/i.test(rest) ? "Triple-click"
        : verb === "rightclick" || /\bright\b/i.test(rest) ? "Right-click" : /\bmiddle\b/i.test(rest) ? "Middle-click" : "Click";
      return `${how} ${verb === "click" && first !== undefined ? named(first) : at}`;
    }
    case "type": return `Type ${first === undefined ? `"${rest}"` : quoted(first)}${on ? ` into ${on}` : ""}`;
    case "fill": return second === undefined ? null : `Type ${quoted(second)} into ${named(first)}`;
    case "drag": return `Drag ${on ?? "from one place to another"}`;
    case "hold": return /^mouse/i.test(rest) ? `Hold the mouse button down${on ? ` on ${on}` : ""}` : `Hold ${keys(rest)} down`;
    case "release": return /^all/i.test(rest) ? "Let go of every key" : /^mouse/i.test(rest) ? `Let go of the mouse button${on ? ` on ${on}` : ""}` : `Let go of ${keys(rest)}`;
    case "tell": return first === undefined ? null : `Tell ${named(first)} to ${rest.replace(/^"[^"]*"\s+to\s+/, "")}`;
    case "open": case "play": return first === undefined ? null : `${verb === "open" ? "Open" : "Play"} ${quoted(first)}`;
  }
  return null;
}

/** An order to an app, and who it reaches: `tell "Mail" to send (...) [to "sam@example.com"]`. */
function told(summary) {
  const [, app, what, to] = summary.match(/^tell "([^"\\]+)" to (.+?)(?: \[to ((?:"(?:[^"\\]|\\.)*"(?:, )?)+)\])?$/s) ?? [];
  if (!app) return null;
  const who = to ? ` to ${[...to.matchAll(new RegExp(SAID, "gs"))].map((m) => quoted(m[1]).slice(1, -1)).join(", ")}` : "";
  const [, subject] = what.match(new RegExp(`^send \\(?first outgoing message whose subject is ${SAID}\\)?$`, "s")) ?? [];
  if (subject !== undefined) return `Send the email ${named(subject)}${who}`;
  return `Tell "${app}" to ${what}${who && ` (it goes${who})`}`;
}

/** `press #7 (button "Send")` -> `Press "Send"`. */
export function question(summary) {
  const asked = told(summary);
  if (asked) return asked;
  const down = summary.match(HELD);
  const [line, target] = split(down ? summary.slice(0, down.index) : summary);
  const [, unknown, field] = target?.match(FOCUSED) ?? [];
  const on = thing(field ?? target);
  // A target in words of its own is shown as it came: nothing is left out.
  const said = (on || unknown || target === undefined) && sentence(line, on);
  const text = said || `${line}${target === undefined ? "" : ` (${target})`}`;
  return text[0].toUpperCase() + text.slice(1)
    + (field ? ", which may send it" : unknown ? ", without knowing what it lands on" : "")
    + (down ? `, with ${keys(down[1])} held down` : "");
}
