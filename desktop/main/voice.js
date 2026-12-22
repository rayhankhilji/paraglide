// Speech to text on this Mac, by the client's `listen`: no key, no download,
// and nothing leaves the computer.
import { spawn } from "node:child_process";

export const HEARS = process.platform === "darwin";

export class Ear {
  /** heard(text, final), failed(why). */
  constructor(client, names, { heard, failed }) {
    const child = (this.child = spawn(client, ["listen", "--words", names.filter((n) => !n.includes(",")).slice(0, 90).join(",")], { stdio: ["pipe", "pipe", "ignore"] }));
    child.stdin.on("error", () => {});
    child.on("error", () => this.#end(() => failed("unsupported")));
    child.on("exit", () => this.#end(() => failed("unsupported")));
    let rest = "";
    child.stdout.on("data", (b) => {
      const lines = (rest + b).split("\n");
      rest = lines.pop();
      for (const line of lines) {
        const { partial, final, error } = JSON.parse(line);
        if (partial !== undefined && !this.over) heard(partial, false);
        if (final !== undefined) this.#end(() => heard(final, true));
        if (error !== undefined) this.#end(() => failed(error));
      }
    });
  }
  #end(tell) {
    if (this.over) return;
    this.over = true;
    tell();
  }
  hear(pcm) {
    if (!this.child.stdin.writableEnded) this.child.stdin.write(Buffer.from(pcm));
  }
  /** That was all: the final words follow. */
  finish() {
    this.child.stdin.end();
  }
  drop() {
    this.over = true;
    this.child.kill();
  }
}
