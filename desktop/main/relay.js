// Sits on the socket between the brain and the platform client (macOS,
// Windows or Linux). Both keep speaking their own protocol; the relay shows
// every event to the interface and adds what the user says or decides.
import { createHmac, randomBytes, timingSafeEqual } from "node:crypto";
import { EventEmitter } from "node:events";
import { WebSocket, WebSocketServer } from "ws";
import { isDrawing, place } from "./draw.js";

const proof = (token, role, nonce) =>
  createHmac("sha256", token).update(`paraglide owner ${role}\n${nonce}`).digest("hex");
const same = (a, b) => typeof a === "string" && a.length === b.length && timingSafeEqual(Buffer.from(a), Buffer.from(b));

/** Where a frame pixel is on the desktop, in points. */
export function toDesktop(target, frame, displays) {
  if (!target || !frame?.width || !frame?.height) return null;
  const d = displays.find((x) => x.id === (target.display ?? frame.display)) ?? displays[0];
  if (!d) return null;
  const [ox, oy] = d.origin ?? [0, 0];
  const [rx, ry, rw, rh] = frame.region ?? [ox, oy, d.width_pt, d.height_pt];
  return { x: rx + (target.x / frame.width) * rw, y: ry + (target.y / frame.height) * rh };
}

const KEPT_FRAMES = 64;
const HELD_MS = 15_000; // the brain waits 30 s for a line
const BLOCKED = "input_blocked"; // macOS dropped a click
const AUDIO_IN = 2;
const VOICE_OUT = 3;
const HEAD_BYTES = 13;

const acts = (line) => !/^\s*(?:say|done|note|task|inspect|wait)\b/i.test(line) && !isDrawing(line);

/** Events: open, message(type, data) with `at` on commands that have a place, move({ x, y }), draw(drawing), voice(pcm), escaped, blocked, closed(reason). */
export class Relay extends EventEmitter {
  /** `draws`: this client leaves the drawing to us, panels too, and says when it may be shown. */
  constructor({ brainUrl, ownerToken, draws = false, mac = null }) {
    super();
    this.brainUrl = brainUrl;
    this.ownerToken = ownerToken;
    this.draws = draws;
    this.mac = mac; // (what, value) -> text: done here, not by the client
    this.frames = new Map();
    this.drawings = new Map(); // sent to the client, not answered yet
    this.displays = [];
    this.audioSeq = 0;
    this.held = []; // lines for the client that wait: [message, timer]
  }

  /** While the user types to Paraglide, no line reaches the client. One that
   * waits too long is handed back, and planned again on what is there then. */
  hold(yes) {
    this.holding = yes;
    if (yes) return;
    for (const [m, timer] of this.held.splice(0)) {
      clearTimeout(timer);
      if (this.client?.readyState === WebSocket.OPEN) this.client.send(JSON.stringify(m));
    }
  }
  #forget() {
    for (const [, timer] of this.held.splice(0)) clearTimeout(timer);
  }
  #keep(m) {
    this.held.push([m, setTimeout(() => this.handBack(m), HELD_MS)]);
    return null;
  }
  /** What waits (or only `one` of it) never runs: the brain plans again. */
  handBack(one) {
    for (const [m, timer] of this.held.filter(([m]) => !one || m === one)) {
      clearTimeout(timer);
      const results = m.data.cmds.map(({ cmd_id }) => ({ cmd_id, at: this.clientNow ?? 0, ok: false, error: "stale_target" }));
      this.send("computer.command.results", { results });
    }
    this.held = one ? this.held.filter(([m]) => m !== one) : [];
  }

  async listen() {
    // No page in a browser can connect: browsers always send an Origin.
    this.server = new WebSocketServer({
      host: "127.0.0.1", port: 0, path: "/v1/session", maxPayload: 32 << 20, perMessageDeflate: false,
      verifyClient: ({ origin }) => !origin && !this.client,
    });
    this.server.on("connection", (ws) => this.#join(ws));
    await new Promise((ok, no) => this.server.once("listening", ok).once("error", no));
    return `ws://127.0.0.1:${this.server.address().port}/v1/session`;
  }

  #join(client) {
    if (this.client) return client.close(1008, "one client only");
    this.client = client;
    const brain = (this.brain = new WebSocket(this.brainUrl, { maxPayload: 32 << 20, perMessageDeflate: false }));
    const waiting = [];
    const up = (raw, binary) => (brain.readyState === WebSocket.OPEN ? brain.send(raw, { binary }) : waiting.push([raw, binary]));
    brain.on("open", () => waiting.splice(0).forEach(([raw, binary]) => brain.send(raw, { binary })));
    client.on("message", (raw, binary) => up(binary ? raw : this.#fromClient(raw.toString()), binary));
    brain.on("message", (raw, binary) => {
      // The interface has the speakers: it plays the voice, and can cut it off.
      if (binary && raw[0] === VOICE_OUT) return this.emit("voice", raw.subarray(HEAD_BYTES));
      const out = binary ? raw : this.#fromBrain(raw.toString());
      if (out !== null && client.readyState === WebSocket.OPEN) client.send(out, { binary });
    });
    const end = (why) => {
      this.#forget();
      client.close();
      brain.close();
      if (this.client !== client) return;
      this.client = this.brain = null;
      this.ready = false;
      this.emit("closed", why);
    };
    client.on("close", () => end("client"));
    client.on("error", () => end("client"));
    brain.on("close", (_code, why) => end(why.toString() || "brain"));
    brain.on("error", (e) => end(e.message));
  }

  #fromClient(raw) {
    const m = JSON.parse(raw);
    if (typeof m.ts === "number") this.clientNow = m.ts;
    if (m.type === "session.create") {
      this.displays = m.data.displays ?? [];
      if (this.draws) m.data.capabilities = [...(m.data.capabilities ?? []), "draw", "sheets", "names", ...(this.mac ? ["mac"] : [])];
      if (this.ownerToken) {
        this.nonce = randomBytes(32).toString("hex");
        m.data = { ...m.data, owner_nonce: this.nonce, owner_proof: proof(this.ownerToken, "app", this.nonce) };
      }
      return JSON.stringify(m);
    } else if (m.type === "media.frame.meta") {
      this.frames.set(m.data.seq, m.data);
      if (this.frames.size > KEPT_FRAMES) this.frames.delete(this.frames.keys().next().value);
    } else if (m.type === "computer.input.nack") {
      if (m.data.scope === "escape") this.emit("escaped");
    } else if (m.type === "computer.command.results") {
      if (m.data.results?.some((r) => r.error?.startsWith(BLOCKED))) this.emit("blocked");
      this.emit("landed");
      for (const r of m.data.results ?? []) {
        const drawing = this.drawings.get(r.cmd_id);
        this.drawings.delete(r.cmd_id);
        // Not over a password field: only the client can see where those are.
        if (drawing && r.ok) this.emit("draw", drawing);
      }
    } else if (m.type === "ax.elements") {
      if (!m.data.unchanged) this.table = m.data;
    }
    return raw;
  }

  /** What the client should see, or null when the relay keeps it. */
  #fromBrain(raw) {
    const m = JSON.parse(raw);
    if (m.type === "session.created") {
      if (this.ownerToken && !same(m.data.owner_proof, proof(this.ownerToken, "brain", this.nonce))) {
        this.brain.close();
        return null;
      }
      delete m.data.owner_proof;
      this.ready = true;
      this.emit("open", m.data);
      return JSON.stringify(m);
    }
    if (m.type === "computer.safety.started") {
      // Being checked, not yet allowed: the cursor can already set off.
      const at = toDesktop(m.data.target, this.#frame(m.data.frame_seq), this.displays);
      if (at) this.emit("move", at);
    }
    if (m.type === "computer.commands") {
      for (const c of m.data.cmds) {
        const { target, frame, box } = c.element ? this.#element(c.element) : { target: c.target, frame: this.#frame(c.frame_seq ?? m.data.frame_seq) };
        const at = (x, y) => toDesktop({ x, y }, frame, this.displays);
        c.at = target ? at(target.x, target.y) : null;
        if (!isDrawing(c.line)) continue;
        c.draws = true;
        const [a, b] = box ? [at(box.x, box.y), at(box.x + box.w, box.y + box.h)] : [];
        const drawing = place(c.line, at, a && { x: a.x, y: a.y, w: b.x - a.x, h: b.y - a.y });
        if (drawing) this.drawings.set(c.cmd_id, drawing);
      }
    }
    if (m.type === "ink.draw" && m.data.shape === "rect") {
      const { x, y, w, h } = m.data.params;
      const drawing = place(`box ${x} ${y} ${w} ${h}`, (px, py) => toDesktop({ x: px, y: py }, this.#frame(), this.displays));
      if (drawing) this.emit("draw", { ...drawing, ms: m.data.ttl_ms });
    }
    if (m.type === "mac.do") {
      const { query_id, what, value } = m.data;
      const tell = (ok, text) => this.send("mac.result", { query_id, ok, text: String(text ?? "").slice(0, 4000) });
      Promise.resolve().then(() => this.mac(what, value)).then((t) => tell(true, t), (e) => tell(false, e.message));
      return null;
    }
    // The task ended or was stopped: what still waits must not run after it.
    if (m.type === "computer.label.updated" && ["Paused", "Listening"].includes(m.data.label)) this.#forget();
    this.emit("message", m.type, m.data);
    if (m.type === "computer.commands" && this.holding && m.data.cmds.some((c) => acts(c.line))) return this.#keep(m);
    // The interface asks the user; the client would answer from a fixed policy.
    // And it is the interface that draws the panels.
    return ["confirm.request", "sheet.update", "speech.names"].includes(m.type) ? null : raw;
  }

  #frame(seq) {
    return this.frames.get(seq) ?? [...this.frames.values()].at(-1);
  }

  /** The middle of a numbered control, in the frame its table was made for. */
  #element({ table, n }) {
    const e = this.table?.table === table && this.table.elements.find((x) => x.n === n);
    if (!e) return {};
    const [width, height] = this.table.frame ?? [];
    return { target: { x: e.x + e.w / 2, y: e.y + e.h / 2 }, box: e, frame: { ...this.#frame(this.table.frame_seq), width, height } };
  }

  send(type, data = {}) {
    if (type === "computer.input.nack") this.#forget();
    if (!this.ready || this.brain?.readyState !== WebSocket.OPEN) return false;
    this.brain.send(JSON.stringify({ type, data }));
    return true;
  }

  /** PCM16, 24 kHz, mono. */
  audio(pcm) {
    if (!this.ready || this.brain?.readyState !== WebSocket.OPEN) return;
    const head = Buffer.alloc(HEAD_BYTES);
    head.writeUInt8(AUDIO_IN, 0);
    head.writeDoubleBE(performance.now() / 1000, 1);
    head.writeUInt32BE(this.audioSeq++, 9);
    this.brain.send(Buffer.concat([head, Buffer.from(pcm)]));
  }

  close() {
    this.client?.close();
    this.server?.close();
  }
}
