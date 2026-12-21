// What a command line looks like to a person.
const VERBS = {
  click: "Clicking", double: "Opening", press: "Pressing a key", type: "Typing", scroll: "Scrolling", drag: "Moving it", hold: "Moving it",
  release: "Moving it", move: "Looking", inspect: "Looking closer", point: "Look here", open: "Opening", focus: "Switching apps",
  wait: "Waiting for the app", copy: "Copying", box: "Showing you", circle: "Showing you", arrow: "Showing you", highlight: "Showing you", answer: "Writing",
};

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
