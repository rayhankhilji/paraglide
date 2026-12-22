// Which task the bar is about. The brain numbers its tasks and reports every
// one that changes, also those the planner added and those already stopped.
const RUNS = new Set(["active", "queued"]);

export class Tasks {
  #active = new Set();
  #dropped = new Set();

  /** Whether one is running. */
  get busy() {
    return this.#active.size > 0;
  }

  /** Whether this `task.updated` is news for the user. The end of one task is
   * not, while another goes on; nor is the end of one they stopped themselves. */
  heard({ task_id: id, state }) {
    if (RUNS.has(state)) {
      if (state === "active") this.#active.add(id);
      this.#dropped.delete(id);
      return true;
    }
    this.#active.delete(id);
    return !this.#dropped.delete(id) && !this.busy;
  }

  /** The user stopped everything: what still arrives about it is old. */
  drop() {
    for (const id of this.#active) this.#dropped.add(id);
    this.#active.clear();
  }

  /** The brain that numbered them is gone. */
  forget() {
    this.#active.clear();
    this.#dropped.clear();
  }
}
