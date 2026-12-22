// Sits on the socket between the brain and the platform client (macOS,
// Windows or Linux). Both keep speaking their own protocol; the relay shows
// every event to the interface and adds what the user says or decides.
import { createHmac, randomBytes, timingSafeEqual } from "node:crypto";
import { EventEmitter } from "node:events";
import { WebSocket, WebSocketServer } from "ws";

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
const BLOCKED = "input_blocked"; // macOS dropped a click
const AUDIO_IN = 2;
const VOICE_OUT = 3;
const HEAD_BYTES = 13;

/** Events: open, message(type, data) with `at` on commands that have a place, move({ x, y }), ink(drawing), voice(pcm), escaped, blocked, closed(reason). */
export class Relay extends EventEmitter {
  constructor({ brainUrl, ownerToken }) {
    super();
    this.brainUrl = brainUrl;
    this.ownerToken = ownerToken;
    this.frames = new Map();
    this.displays = [];
    this.audioSeq = 0;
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
    if (m.type === "session.create") {
      this.displays = m.data.displays ?? [];
      if (this.ownerToken) {
        this.nonce = randomBytes(32).toString("hex");
        m.data = { ...m.data, owner_nonce: this.nonce, owner_proof: proof(this.ownerToken, "app", this.nonce) };
        return JSON.stringify(m);
      }
    } else if (m.type === "media.frame.meta") {
      this.frames.set(m.data.seq, m.data);
      if (this.frames.size > KEPT_FRAMES) this.frames.delete(this.frames.keys().next().value);
    } else if (m.type === "computer.input.nack") {
      if (m.data.scope === "escape") this.emit("escaped");
    } else if (m.type === "computer.command.results") {
      if (m.data.results?.some((r) => r.error?.startsWith(BLOCKED))) this.emit("blocked");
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
        const { target, frame } = c.element ? this.#element(c.element) : { target: c.target, frame: this.#frame(c.frame_seq ?? m.data.frame_seq) };
        c.at = toDesktop(target, frame, this.displays);
      }
    }
    if (m.type === "ink.draw") this.#ink(m.data);
    this.emit("message", m.type, m.data);
    // The interface asks the user; the client would answer from a fixed policy.
    return m.type === "confirm.request" ? null : raw;
  }

  #frame(seq) {
    return this.frames.get(seq) ?? [...this.frames.values()].at(-1);
  }

  /** The middle of a numbered control, in the frame its table was made for. */
  #element({ table, n }) {
    const e = this.table?.table === table && this.table.elements.find((x) => x.n === n);
    if (!e) return {};
    const [width, height] = this.table.frame ?? [];
    return { target: { x: e.x + e.w / 2, y: e.y + e.h / 2 }, frame: { ...this.#frame(this.table.frame_seq), width, height } };
  }

  #ink({ shape, params: p, color, ttl_ms }) {
    const frame = this.#frame();
    const at = (x, y) => toDesktop({ x, y }, frame, this.displays);
    const zero = at(0, 0);
    if (!zero && shape !== "clear") return;
    const out = { ...p };
    for (const [x, y] of [["x", "y"], ["x1", "y1"], ["x2", "y2"]]) {
      if (p[x] !== undefined) ({ x: out[x], y: out[y] } = at(p[x], p[y]));
    }
    for (const side of ["w", "h", "r"]) if (p[side] !== undefined) out[side] = at(p[side], p[side])[side === "h" ? "y" : "x"] - zero[side === "h" ? "y" : "x"];
    this.emit("ink", { shape, params: out, color, ttl_ms });
  }

  send(type, data = {}) {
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
