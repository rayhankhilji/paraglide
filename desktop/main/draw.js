// Reads a draw line the brain has checked ("arrow 40 40 300 200 "Here" @a")
// and says where each part of it goes on the desktop. The grammar is x-draw
// in protocol/paraglide-protocol.v1.json.
const ALSO = { highlight: "box", rect: "box", rectangle: "box", oval: "ellipse", polyline: "stroke", highlighter: "marker", badge: "step", eraser: "erase", callout: "card" };
const VERBS = new Set(["box", "circle", "ellipse", "line", "arrow", "stroke", "step", "label", "card", "text", "pen", "marker", "erase", "clear", "answer", "point"]);
const COLORS = new Set(["red", "orange", "yellow", "green", "mint", "teal", "cyan", "blue", "indigo", "purple", "pink", "brown", "gray", "white", "black"]);
const SPEEDS = { slow: 300, normal: 700, fast: 1600 };

const verbOf = (line) => {
  const v = line.trim().split(/\s/, 1)[0].toLowerCase();
  return ALSO[v] ?? v;
};
export const isDrawing = (line) => VERBS.has(verbOf(line));

const unquote = (s) => s.slice(1, -1).replace(/\\(.)/gs, (_, c) => (c === "n" ? "\n" : c));

export function read(line) {
  const out = { verb: verbOf(line), nums: [] };
  const [, ...tokens] = line.trim().match(/"(?:[^"\\]|\\.)*"|[^\s,"]+/gs) ?? [];
  for (const t of tokens) {
    const [key, value] = t.split(/=(.*)/s);
    if (t[0] === '"') out.text = unquote(t);
    else if (/^-?\d+(\.\d+)?$/.test(t)) out.nums.push(Number(t));
    else if (t[0] === "@") out.id = t.slice(1);
    else if (key === "id") out.id = value;
    else if (/^colou?r$/.test(key)) out.color = value.toLowerCase();
    else if (key === "width") out.width = Number(value);
    else if (key === "speed") out.speed = SPEEDS[value] ?? Number(value);
    else if (t === "keep") out.keep = true;
    else if (t === "straight") out.straight = true;
    else if (COLORS.has(t.toLowerCase())) out.color = t.toLowerCase();
  }
  if (out.verb === "step") out.n = out.nums.shift();
  return out;
}

const around = ({ x, y, w, h }, dx, dy = dx) => ({ x: x - dx, y: y - dy, w: w + 2 * dx, h: h + 2 * dy });

/** `at(x, y)`: a frame pixel on the desktop. `el`: the control the line is
 * about, on the desktop. Null when the line has no place to go. */
export function place(line, at, el) {
  const { nums, ...d } = read(line);
  const points = (list) => list.map(([x, y]) => at(x, y));
  const pairs = (list) => Array.from({ length: list.length >> 1 }, (_, i) => [list[2 * i], list[2 * i + 1]]);
  const area = ([x, y, w, h]) => {
    const [a, b] = points([[x, y], [x + w, y + h]]);
    return a && b && { x: a.x, y: a.y, w: b.x - a.x, h: b.y - a.y };
  };
  const done = (more) => (Object.values(more).flat().every(Boolean) ? { ...d, ...more } : null);
  switch (d.verb) {
    case "clear": return d;
    case "erase": return d.id ? d : done({ rect: area(nums) });
    case "answer": return d;
    case "box": return done({ rect: el ? around(el, 5) : area(nums) });
    case "ellipse": return done({ rect: el ? around(el, 12, 9) : area(nums) });
    case "circle": {
      if (!el) return done({ rect: area([nums[0] - nums[2], nums[1] - nums[2], nums[2] * 2, nums[2] * 2]) });
      const r = Math.hypot(el.w, el.h) / 2 + 5;
      return { ...d, rect: { x: el.x + el.w / 2 - r, y: el.y + el.h / 2 - r, w: 2 * r, h: 2 * r } };
    }
    case "arrow":
      if (el) {
        // In from the upper left, or from below when there is no room.
        const up = el.y > 90 ? -1 : 1;
        const edge = { x: el.x + el.w * 0.3, y: up < 0 ? el.y - 6 : el.y + el.h + 6 };
        return { ...d, points: [{ x: edge.x - 76, y: edge.y + up * 62 }, edge] };
      }
      return done({ points: points(pairs(nums)) });
    case "line": case "stroke": return done({ points: points(pairs(nums)) });
    case "pen": case "marker": {
      const path = pairs(nums);
      for (let i = 1; i < path.length; i++) path[i] = [path[i - 1][0] + path[i][0], path[i - 1][1] + path[i][1]];
      return done({ points: points(path) });
    }
    case "step": return done({ at: el ? { x: el.x - 6, y: el.y + el.h / 2 } : at(...nums) });
    case "point": return done({ at: el ? { x: el.x + el.w / 2, y: el.y + el.h / 2 } : at(...nums) });
    case "card": return done({ at: el ? { x: el.x + el.w + 12, y: el.y } : at(...nums) });
    case "label": case "text": return done({ at: el ? { x: el.x + el.w / 2, y: el.y + el.h + 24 } : at(...nums) });
  }
  return null;
}
