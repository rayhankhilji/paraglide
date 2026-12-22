// What the engine did, for when something goes wrong. It stays on this
// computer, starts over with the app, and leaves out everything in quotes:
// what was typed, said or asked.
import { appendFile, mkdirSync, writeFileSync } from "node:fs";
import { dirname } from "node:path";

const MOST = 1 << 20;

export const clean = (line) => line.replace(/"(?:\\.|[^"\\])*"?/g, '"…"').slice(0, 400);

export class Log {
  size = 0;
  constructor(path) {
    this.path = path;
    mkdirSync(dirname(path), { recursive: true });
    writeFileSync(path, "", { mode: 0o600 });
  }
  add(line) {
    const text = `${new Date().toISOString()} ${clean(line)}\n`;
    if ((this.size += text.length) < MOST) appendFile(this.path, text, () => {});
  }
}
