// The engine can plan five steps in one go. This shows them one by one, each
// long enough to see, and hurries when it falls behind.
const HURRY_AT = 4;

export class Pace {
  waiting = [];
  busy = false;
  /** `show` runs in its turn and returns how long to leave it, in ms. */
  add(show) {
    this.waiting.push(show);
    if (!this.busy) this.#next();
  }
  clear() {
    this.waiting = [];
  }
  #next = () => {
    const show = this.waiting.shift();
    this.busy = Boolean(show);
    if (show) setTimeout(this.#next, show() * (this.waiting.length >= HURRY_AT ? 0.4 : 1));
  };
}

/** Both windows hold a step for the same time, so they stay together. */
export const holdFor = (step) => (step.at ? 720 : 460);
