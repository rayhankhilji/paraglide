import assert from "node:assert/strict";
import { test } from "node:test";
import { Tasks } from "../main/tasks.js";

const is = (task_id, state) => ({ task_id, state });

test("the end of one task is not the end while another goes on", () => {
  const tasks = new Tasks();
  assert.ok(tasks.heard(is(1, "active")));
  tasks.heard(is(2, "active"));
  assert.equal(tasks.heard(is(1, "done")), false);
  assert.ok(tasks.busy);
  assert.equal(tasks.heard(is(2, "done")), true);
  assert.ok(!tasks.busy);
});

test("a stopped task that reports late does not end the next one", () => {
  const tasks = new Tasks();
  tasks.heard(is(1, "active"));
  tasks.drop();
  assert.ok(!tasks.busy);
  tasks.heard(is(2, "active"));
  assert.equal(tasks.heard(is(1, "stopped")), false);
  assert.ok(tasks.busy);
  // Taken up again, its end counts.
  tasks.heard(is(2, "done"));
  tasks.heard(is(1, "active"));
  assert.equal(tasks.heard(is(1, "done")), true);
});

test("a task left in the queue does not keep it busy", () => {
  const tasks = new Tasks();
  tasks.heard(is(1, "active"));
  tasks.heard(is(2, "queued"));
  assert.equal(tasks.heard(is(1, "done")), true);
  assert.ok(!tasks.busy);
});
