// What a panel works out by itself: "=p*(1+r/100)^t" over its own sliders.
// A small parser and no eval: a formula can count, and nothing else.
const TOKEN = /\s*(?:(\d+(?:\.\d+)?|\.\d+)|([A-Za-z_]\w*)|(<=|>=|==|!=|&&|\|\||[-+*/^%(),?:<>!]))/y;
const WORKS = {
  min: Math.min, max: Math.max, round: (v, d = 0) => Math.round(v * 10 ** d) / 10 ** d, floor: Math.floor, ceil: Math.ceil, abs: Math.abs, sqrt: Math.sqrt,
  log: Math.log, log10: Math.log10, exp: Math.exp, pow: Math.pow, sin: Math.sin, cos: Math.cos, tan: Math.tan, if: (c, a, b) => (c ? a : b),
};
const FIXED = { pi: Math.PI, e: Math.E };
const RANK = { "||": 1, "&&": 2, "==": 3, "!=": 3, "<": 4, ">": 4, "<=": 4, ">=": 4, "+": 5, "-": 5, "*": 6, "/": 6, "%": 6 };
const DO = {
  "||": (a, b) => a || b, "&&": (a, b) => a && b, "==": (a, b) => +(a === b), "!=": (a, b) => +(a !== b), "<": (a, b) => +(a < b), ">": (a, b) => +(a > b),
  "<=": (a, b) => +(a <= b), ">=": (a, b) => +(a >= b), "+": (a, b) => a + b, "-": (a, b) => a - b, "*": (a, b) => a * b, "/": (a, b) => a / b, "%": (a, b) => a % b,
};

export const isFormula = (v) => typeof v === "string" && v.startsWith("=");

function read(text) {
  const out = [];
  TOKEN.lastIndex = 0;
  while (TOKEN.lastIndex < text.trimEnd().length) {
    const m = TOKEN.exec(text);
    if (!m) throw new Error("not a formula");
    out.push(m[1] !== undefined ? { n: Number(m[1]) } : m[2] ? { name: m[2] } : { op: m[3] });
  }
  return out;
}

/** (names -> numbers) -> number. Throws when it is no formula. */
export function formula(text) {
  const tokens = read(text.slice(1));
  let i = 0;
  const is = (op) => tokens[i]?.op === op;
  const take = (op) => {
    if (!is(op)) throw new Error(`expected ${op}`);
    i++;
  };
  const choice = () => {
    const test = binary(1);
    if (!is("?")) return test;
    i++;
    const yes = choice();
    take(":");
    const no = choice();
    return (v) => (test(v) ? yes(v) : no(v));
  };
  const binary = (rank) => {
    let left = unary();
    while (RANK[tokens[i]?.op] >= rank) {
      const op = tokens[i++].op;
      const [a, b] = [left, binary(RANK[op] + 1)];
      left = (v) => DO[op](a(v), b(v));
    }
    return left;
  };
  const unary = () => {
    if (is("-")) return i++, ((x) => (v) => -x(v))(unary());
    if (is("+")) return i++, unary();
    if (is("!")) return i++, ((x) => (v) => +!x(v))(unary());
    const base = atom();
    if (!is("^")) return base;
    i++;
    const power = unary();
    return (v) => base(v) ** power(v);
  };
  const atom = () => {
    const t = tokens[i++];
    if (!t) throw new Error("it ends too soon");
    if (t.n !== undefined) return () => t.n;
    if (t.op === "(") {
      const x = choice();
      take(")");
      return x;
    }
    if (!t.name) throw new Error(`unexpected ${t.op}`);
    if (is("(")) {
      if (!Object.hasOwn(WORKS, t.name)) throw new Error(`no function ${t.name}`);
      i++;
      const args = [];
      while (!is(")")) {
        args.push(choice());
        if (!is(")")) take(",");
      }
      i++;
      return (v) => WORKS[t.name](...args.map((a) => a(v)));
    }
    return (v) => {
      const x = Object.hasOwn(v, t.name) ? v[t.name] : FIXED[t.name];
      return x === undefined ? NaN : Number(x);
    };
  };
  const all = choice();
  if (i < tokens.length) throw new Error("something is left over");
  return all;
}
