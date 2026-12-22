import assert from "node:assert/strict";
import { test } from "node:test";
import { isDrawing, place, read } from "../main/draw.js";

const twice = (x, y) => ({ x: x * 2, y: y * 2 });

test("a draw line is read as the brain wrote it", () => {
  assert.deepEqual(read('arrow 40 40 300 200 "Say \\"hi\\"" color=red id=a keep'), { verb: "arrow", nums: [40, 40, 300, 200], text: 'Say "hi"', color: "red", id: "a", keep: true });
  assert.equal(read('step 2 @e4 "Then this"').n, 2);
  assert.ok(isDrawing('highlight 1 2 3 4'));
  assert.ok(!isDrawing("click 10 10"));
});

test("a drawing lands on the desktop, and one without a place is not drawn", () => {
  assert.deepEqual(place("box 10 20 30 40", twice).rect, { x: 20, y: 40, w: 60, h: 80 });
  assert.deepEqual(place("pen 10 10 5 0 5 5", twice).points, [{ x: 20, y: 20 }, { x: 30, y: 20 }, { x: 40, y: 30 }]);
  assert.deepEqual(place('box @e1 "Export"', twice, { x: 100, y: 100, w: 50, h: 20 }).rect, { x: 95, y: 95, w: 60, h: 30 });
  assert.equal(place("box 10 20 30 40", () => null), null);
});
