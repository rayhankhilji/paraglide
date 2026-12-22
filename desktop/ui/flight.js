// The cursor's way from one place to the next: quick off the mark, a shallow
// arc, and there before you could have moved the mouse yourself.
import { clamp } from "./motion.js";

export const duration = (distance) => clamp(80 + distance * 0.075, 90, 180);
const ease = (k) => 1 - (1 - k) ** 3.2;

export function flight(from, to, { length, bend = 0.07 } = {}) {
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const far = Math.hypot(dx, dy) || 1;
  const lift = Math.min(far * bend, bend * 660) * (dx < 0 ? 1 : -1);
  const mid = { x: from.x + dx / 2 - (dy / far) * lift, y: from.y + dy / 2 + (dx / far) * lift };
  length ??= duration(far);
  return {
    length, far, bank: clamp(dx / 900, -1, 1),
    at(ms) {
      const k = ease(clamp(ms / length));
      const j = 1 - k;
      return { x: j * j * from.x + 2 * j * k * mid.x + k * k * to.x, y: j * j * from.y + 2 * j * k * mid.y + k * k * to.y };
    },
  };
}
