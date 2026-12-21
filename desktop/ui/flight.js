// The cursor's way from one place to the next: a shallow arc, quick for a
// short hop and never slow enough to wait for.
import { clamp } from "./motion.js";

export const duration = (distance) => clamp(190 + distance * 0.42, 220, 760);
const ease = (k) => (k < 0.5 ? 4 * k ** 3 : 1 - (2 - 2 * k) ** 3 / 2);

export function flight(from, to) {
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const far = Math.hypot(dx, dy) || 1;
  const lift = Math.min(far * 0.12, 64) * (dx < 0 ? 1 : -1);
  const mid = { x: from.x + dx / 2 - (dy / far) * lift, y: from.y + dy / 2 + (dx / far) * lift };
  const length = duration(far);
  return {
    length,
    at(ms) {
      const t = clamp(ms / length);
      const k = ease(t);
      const j = 1 - k;
      return {
        x: j * j * from.x + 2 * j * k * mid.x + k * k * to.x,
        y: j * j * from.y + 2 * j * k * mid.y + k * k * to.y,
        // 0 at rest, 1 at the fastest point of a long flight.
        speed: Math.sin(Math.PI * t) ** 2 * clamp(far / 700),
        way: Math.atan2(dy, dx),
      };
    },
  };
}
