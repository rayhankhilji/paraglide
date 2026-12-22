// Paraglide's cursor: a folded wing that leaves a line of wind behind it.
// Drawn on a canvas, so the trail follows the flight exactly at any speed.
import { Spring, animator, clamp, reduced } from "./motion.js";
import { flight } from "./flight.js";

const TRAIL_STEPS = 28;
const RING_MS = 380;
// The wing, tip at the origin, lying along the diagonal like any pointer.
const WING = 30;
const NOTCH = 20;
const SPREAD = 0.41;
const on = (r, turn) => [r * Math.cos(Math.PI / 4 + turn), r * Math.sin(Math.PI / 4 + turn)];
const [L, N, R] = [on(WING, SPREAD), on(NOTCH, 0), on(WING, -SPREAD)];

const outline = new Path2D();
{
  const pts = [[0, 0], R, N, L];
  const round = [2.2, 3.4, 2.4, 3.4];
  outline.moveTo((L[0] + 0) / 2, (L[1] + 0) / 2);
  pts.forEach((p, i) => outline.arcTo(...p, ...pts[(i + 1) % 4], round[i]));
  outline.closePath();
}
const shade = new Path2D(`M-1 -1L${R[0] + 4} ${R[1] - 6}L${R[0] + 4} ${R[1] + 4}L${N[0] + 3} ${N[1] + 3}Z`);

export class Glider {
  constructor(canvas, { size = 1, trail = 150 } = {}) {
    this.canvas = canvas;
    this.size = size;
    this.trail = trail; // ms of wind behind it
    this.c = canvas.getContext("2d");
    this.at = { x: 0, y: 0 };
    this.shown = new Spring(0, 0.2, 0.9);
    this.press = new Spring(1, 0.18, 0.55);
    this.bank = new Spring(0, 0.26, 0.5);
    this.rings = [];
    this.wake = animator((dt, now) => this.#frame(dt, now));
    new ResizeObserver(() => (this.#fit(), this.wake())).observe(canvas);
    this.#fit();
  }

  #fit() {
    const { width, height } = this.canvas.getBoundingClientRect();
    const dpr = devicePixelRatio;
    Object.assign(this.canvas, { width: Math.round(width * dpr), height: Math.round(height * dpr) });
    Object.assign(this, { width, height, dpr });
  }

  place(at) {
    this.at = at;
    this.trip = null;
  }

  /** Resolves on arrival. */
  fly(to, way) {
    this.shown.to(1);
    this.trip?.landed();
    return new Promise((landed) => {
      if (reduced.matches || Math.hypot(to.x - this.at.x, to.y - this.at.y) < 1) {
        this.place(to);
        landed();
      } else {
        const path = flight(this.at, to, way);
        this.trip = { path, landed, start: performance.now(), open: true };
        this.bank.to(path.bank * 0.42, 0.1, 1);
      }
      this.wake();
    });
  }

  click() {
    this.press.jump(0.74);
    this.press.to(1);
    this.rings.push({ ...this.at, start: performance.now() });
    this.wake();
  }

  hide() {
    this.shown.to(0);
    this.wake();
  }

  #frame(dt, now) {
    const { c, trip } = this;
    c.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    c.clearRect(0, 0, this.width, this.height);
    let going = [this.shown, this.press, this.bank].map((s) => s.step(dt)).some(Boolean);
    if (trip) {
      const ms = now - trip.start;
      if (trip.open) {
        this.at = trip.path.at(ms);
        if (ms >= trip.path.length) {
          trip.open = false;
          this.bank.to(0, 0.3, 0.45);
          trip.landed();
        }
      }
      if (ms > trip.path.length + this.trail && this.trip === trip) this.trip = null;
      else this.#trail(trip.path, ms);
      going = true;
    }
    this.rings = this.rings.filter((r) => now - r.start < RING_MS);
    for (const r of this.rings) this.#ring(r, (now - r.start) / RING_MS);
    if (this.shown.value > 0.01) this.#wing();
    return going || this.rings.length > 0;
  }

  #trail(path, ms) {
    const { c } = this;
    const pts = Array.from({ length: TRAIL_STEPS + 1 }, (_, i) => path.at(ms - (this.trail * i) / TRAIL_STEPS));
    const [head, tail] = [pts[0], pts[TRAIL_STEPS]];
    const long = Math.hypot(head.x - tail.x, head.y - tail.y);
    if (long < 2) return;
    // From the middle of the wing, not its tip.
    const off = 9 * this.size;
    const paint = c.createLinearGradient(tail.x + off, tail.y + off, head.x + off, head.y + off);
    paint.addColorStop(0, "rgb(255 174 25 / 0)");
    paint.addColorStop(0.25, "rgb(255 174 25 / .35)");
    paint.addColorStop(0.55, "rgb(78 204 84 / .7)");
    paint.addColorStop(1, "rgb(30 136 253 / .95)");
    for (const [wide, alpha] of [[17, 0.16], [6.5, 0.95]]) {
      const left = [];
      const right = [];
      pts.forEach((p, i) => {
        const a = pts[Math.max(0, i - 1)];
        const b = pts[Math.min(TRAIL_STEPS, i + 1)];
        const d = Math.hypot(a.x - b.x, a.y - b.y) || 1;
        const w = (wide / 2) * this.size * (1 - i / TRAIL_STEPS) ** 1.3 * clamp(long / 120);
        const [nx, ny] = [(-(a.y - b.y) / d) * w, ((a.x - b.x) / d) * w];
        left.push([p.x + off + nx, p.y + off + ny]);
        right.unshift([p.x + off - nx, p.y + off - ny]);
      });
      c.globalAlpha = alpha * this.shown.value;
      c.fillStyle = paint;
      c.beginPath();
      for (const [x, y] of [...left, ...right]) c.lineTo(x, y);
      c.fill();
    }
    c.globalAlpha = 1;
  }

  #ring({ x, y }, k) {
    const { c } = this;
    const out = 1 - (1 - k) ** 3;
    const r = (5 + 23 * out) * this.size;
    const paint = c.createLinearGradient(x - r, y - r, x + r, y + r);
    paint.addColorStop(0.1, "#1e88fd");
    paint.addColorStop(0.9, "#4ecc54");
    c.strokeStyle = c.fillStyle = paint;
    c.globalAlpha = (1 - k) ** 1.6 * 0.22;
    c.beginPath();
    c.arc(x, y, r, 0, 7);
    c.fill();
    c.globalAlpha = (1 - k) ** 1.4;
    c.lineWidth = 0.4 + 2.6 * (1 - out);
    c.stroke();
    c.globalAlpha = 1;
  }

  #wing() {
    const { c } = this;
    const s = this.size * this.press.value * (0.6 + 0.4 * this.shown.value);
    c.save();
    c.globalAlpha = clamp(this.shown.value);
    c.translate(this.at.x, this.at.y);
    c.rotate(this.bank.value);
    c.scale(s, s);
    c.shadowColor = "rgb(6 26 52 / .38)";
    c.shadowBlur = 9 * this.dpr;
    c.shadowOffsetY = 3.5 * this.dpr;
    c.lineJoin = "round";
    c.lineWidth = 4.2;
    c.strokeStyle = "#fff";
    c.stroke(outline);
    c.shadowColor = "transparent";
    const paint = c.createLinearGradient(0, 0, N[0] * 1.35, N[1] * 1.35);
    paint.addColorStop(0, "#63b8ff");
    paint.addColorStop(0.55, "#1e88fd");
    paint.addColorStop(1, "#1273ec");
    c.fillStyle = paint;
    c.fill(outline);
    // The fold: one half of the wing is turned from the light.
    c.clip(outline);
    c.fillStyle = "rgb(4 52 138 / .34)";
    c.fill(shade);
    c.restore();
  }
}
