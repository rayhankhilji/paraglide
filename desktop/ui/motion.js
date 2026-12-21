// Springs and timing shared by the bar, the cursor and the welcome film.
export const reduced = matchMedia("(prefers-reduced-motion: reduce)");
export const clamp = (v, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));
export const mix = (a, b, k) => a + (b - a) * k;
/** 0 before `from`, 1 after `to`, easing at both ends. */
export const smooth = (from, to, t) => {
  const k = clamp((t - from) / (to - from));
  return k * k * (3 - 2 * k);
};
/** Fast start, long settle. */
export const settle = (from, to, t) => 1 - (1 - clamp((t - from) / (to - from))) ** 4;

const STEP = 1 / 240;

export class Spring {
  constructor(value, response = 0.34, damping = 0.86) {
    Object.assign(this, { value, target: value, velocity: 0, response, damping });
  }
  to(target, response = this.response, damping = this.damping) {
    Object.assign(this, { target, response, damping });
    if (reduced.matches) this.jump(target);
  }
  jump(value) {
    Object.assign(this, { value, target: value, velocity: 0 });
  }
  /** Moves on by `dt` seconds; true while it is still moving. */
  step(dt) {
    const w = (2 * Math.PI) / this.response;
    for (let left = Math.min(dt, 0.05); left > 1e-9; left -= STEP) {
      const h = Math.min(STEP, left);
      this.velocity += (w * w * (this.target - this.value) - 2 * this.damping * w * this.velocity) * h;
      this.value += this.velocity * h;
    }
    if (Math.abs(this.velocity) > 0.01 || Math.abs(this.target - this.value) > 0.005) return true;
    this.jump(this.target);
    return false;
  }
}

/** Calls `frame(dt, now)` each frame while it returns true. Returns `wake`. */
export function animator(frame) {
  let last = 0;
  let live = false;
  const tick = (now) => {
    const dt = last ? (now - last) / 1000 : 1 / 60;
    last = now;
    live = frame(dt, now);
    if (live) requestAnimationFrame(tick);
    else last = 0;
  };
  return () => {
    if (!live) requestAnimationFrame(tick);
    live = true;
  };
}

/** New words rise into place while the old ones blur away. */
export function swapText(el, text) {
  if (el.dataset.text === text) return;
  el.dataset.text = text;
  const old = el.lastElementChild;
  const next = document.createElement("span");
  next.textContent = text;
  el.append(next);
  const time = { duration: 320, easing: "cubic-bezier(.2,.8,.2,1)", fill: "both" };
  if (!old) return;
  old.style.position = "absolute";
  old.style.inset = "0 auto auto 0";
  old.animate([{}, { opacity: 0, filter: "blur(6px)", translate: "0 -8px" }], { ...time, duration: 200 }).finished.then(() => old.remove());
  next.animate([{ opacity: 0, filter: "blur(6px)", translate: "0 8px" }, { opacity: 1, filter: "blur(0)", translate: "0 0" }], time);
}
