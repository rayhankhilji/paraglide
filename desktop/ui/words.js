// What a command line looks like to a person.
const VERBS = {
  click: "Clicking", double: "Opening", press: "Pressing a key", type: "Typing", scroll: "Scrolling", drag: "Moving it", hold: "Moving it",
  release: "Moving it", move: "Looking", inspect: "Looking closer", point: "Look here", open: "Opening", focus: "Switching apps",
  wait: "Waiting for the app", copy: "Copying", box: "Showing you", circle: "Showing you", arrow: "Showing you", highlight: "Showing you", answer: "Writing",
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

/** The microphone picked up Paraglide's own voice. */
export function isEcho(heard, spoken) {
  const words = say(heard).split(" ").filter(Boolean);
  const own = new Set(say(spoken).split(" "));
  return words.filter((w) => own.has(w)).length >= words.length * 0.6;
}

const QUIET = new Set(["say", "done", "note", "task", "ink"]);
const verbOf = (line) => line.trim().split(/\s/, 1)[0].toLowerCase();

// "press #4" is a button; "press cmd+t" is keys.
const isButton = (line) => /^press #\d+/i.test(line.trim());
export const isClick = (line) => ["click", "double"].includes(verbOf(line)) || isButton(line);

/** Not something the user would see happen. */
export const isQuiet = (line) => QUIET.has(verbOf(line));

export function describe(line) {
  if (isButton(line)) return VERBS.click;
  const verb = verbOf(line);
  const rest = line.trim().slice(verb.length).trim().replace(/^"(.*)"$/, "$1");
  if (verb === "open" && /^[\w .-]{1,24}$/.test(rest)) return `Opening ${rest}`;
  if (verb === "press" && /^[a-z0-9+]{1,24}$/i.test(rest)) return `Pressing ${rest.split("+").map((k) => k[0].toUpperCase() + k.slice(1)).join(" ")}`;
  if (verb === "scroll" && /up|down|left|right/.test(rest)) return `Scrolling ${rest.match(/up|down|left|right/)[0]}`;
  return VERBS[verb] ?? "Working";
}

/** "press return (send)" -> "Press return to send". */
export function question(summary) {
  const joins = { press: "to", type: "into" }[verbOf(summary)];
  const s = joins ? summary.replace(/\s*\(([^)]+)\)$/, ` ${joins} $1`) : summary;
  return s[0].toUpperCase() + s.slice(1);
}
