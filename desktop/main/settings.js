// What the user chose. Keys go through the system's own secret store.
import { existsSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import electron from "electron";
import { STAYS } from "./engine.js";
import { SPEECH } from "./speech.js";

const { net, safeStorage } = electron;

// models: what plans, by speed, the newest first. The company's own list
// says which of them a key can use. decider: what judges a click before it
// happens; without one, the offline word list would ask about nearly every
// click on screen. careful: who writes the orders that need no screen, and
// who is asked as well when that one is late. quick: who does it on Fast, and
// who tells, hands-free, whether words were meant for Paraglide.
export const MODELS = {
  anthropic: {
    name: "Anthropic", decider: "structured:anthropic:claude-haiku-5-5", quick: "anthropic:claude-haiku-5-5", careful: "anthropic:claude-sonnet-5-6", env: "ANTHROPIC_API_KEY",
    models: { fast: ["claude-haiku-5-5"], balanced: ["claude-sonnet-5-6", "claude-sonnet-5-5"], smart: ["claude-opus-5-6", "claude-opus-5-5"] },
    hint: "sk-ant-…", page: "https://platform.claude.com/settings/keys",
    check: "https://api.anthropic.com/v1/models?limit=1000", headers: (key) => ({ "x-api-key": key, "anthropic-version": "2023-06-01" }),
  },
  openai: {
    name: "OpenAI", decider: "openai:gpt-6-luna", quick: "openai:gpt-6-luna", careful: "openai:gpt-6.1-terra", env: "OPENAI_API_KEY",
    models: { fast: ["gpt-6-luna"], balanced: ["gpt-6.1-terra"], smart: ["gpt-6.1-sol", "gpt-6-sol"] },
    stt: "openai:gpt-4o-mini-transcribe", live: "openai-realtime:gpt-realtime-2.1",
    hint: "sk-…", page: "https://platform.openai.com/api-keys",
    check: "https://api.openai.com/v1/models", headers: (key) => ({ authorization: `Bearer ${key}` }),
  },
  openrouter: {
    name: "OpenRouter", decider: "structured:openrouter:anthropic/claude-haiku-5.5", env: "OPENROUTER_API_KEY",
    quick: "openrouter:qwen/qwen3.8-27b@Cerebras,openrouter:anthropic/claude-haiku-5.5",
    careful: "openrouter:anthropic/claude-sonnet-5.6@google-vertex~low,openrouter:anthropic/claude-sonnet-5.6~low",
    models: { fast: ["anthropic/claude-haiku-5.5"], balanced: ["anthropic/claude-sonnet-5.6", "anthropic/claude-sonnet-5.5"], smart: ["anthropic/claude-opus-5.6", "anthropic/claude-opus-5.5"] },
    hint: "sk-or-…", page: "https://openrouter.ai/settings/keys",
    check: "https://openrouter.ai/api/v1/key", list: "https://openrouter.ai/api/v1/models", headers: (key) => ({ authorization: `Bearer ${key}` }),
  },
  demo: { name: "Demo" },
};

/** Everything on the settings page, with what it is until changed. */
export const CHOICES = {
  speed: { is: "balanced", of: ["fast", "balanced", "smart"] },
  ask: { is: "risky", of: ["risky", "never"] }, // never: only before quitting or closing something
  where: { is: "pointer", of: ["pointer", "background"] },
  speech: { is: "cloud", of: ["cloud", "here"] }, // who hears and speaks; cloud needs a key that can (speech.js)
  voice: { is: "", text: 120 }, // a voice by name, or the best one
  rate: { is: 1.1, from: 0.8, to: 1.6 },
  trail: { is: true, of: [true, false] }, // the breath of wind behind the cursor
  record: { is: false, of: [true, false] }, // each task with its screenshots and typed text, for `make logs`
  about: { is: "", text: 1200 },
};

const fits = ({ of, text, from, to }, v) => (of ? of.includes(v) : text ? typeof v === "string" && v.length <= text : typeof v === "number" && v >= from && v <= to);

const fetched = (m, url, key) => (net ?? globalThis).fetch(url, { headers: m.headers(key), signal: AbortSignal.timeout(8000) });

/** Whether the company takes this key. Being offline is not the key's fault. */
async function refused(m, key) {
  try {
    const { status } = await fetched(m, m.check, key);
    return status === 401 || status === 403;
  } catch {
    return false;
  }
}

/** The first of these this key can use; the oldest of them when the company can't say. */
export async function usable(m, wanted, key) {
  try {
    const { data } = await (await fetched(m, m.list ?? m.check, key)).json();
    // Listed as itself, or with the day it came out.
    return wanted.find((id) => data.some((x) => x.id === id || x.id.startsWith(`${id}-20`))) ?? null;
  } catch {
    return wanted.at(-1);
  }
}

export class Settings {
  /** `safe`: where keys are sealed, the system's own store. */
  constructor(path, safe = safeStorage) {
    this.path = path;
    this.safe = safe;
    try {
      this.data = existsSync(path) ? JSON.parse(readFileSync(path, "utf8")) : {};
    } catch {
      this.data = {};
    }
    // It was on for everyone once: whoever set the app up then keeps it.
    if (this.data.model && this.data.record === undefined) this.save({ record: true });
  }
  save(change) {
    Object.assign(this.data, change);
    writeFileSync(`${this.path}.new`, JSON.stringify(this.data), { mode: 0o600 });
    renameSync(`${this.path}.new`, this.path);
  }
  get(name) {
    const c = CHOICES[name];
    return fits(c, this.data[name]) ? this.data[name] : c.is;
  }
  /** The chosen model's entry, or nothing yet. */
  get model() {
    return Object.hasOwn(MODELS, this.data.model ?? "") ? MODELS[this.data.model] : undefined;
  }
  #key(model) {
    const sealed = this.data.keys?.[model];
    return sealed && this.safe.decryptString(Buffer.from(sealed, "base64"));
  }
  /** An error to show, or nothing. */
  async setModel(model, key) {
    const m = Object.hasOwn(MODELS, model) && MODELS[model];
    if (!m) return "Pick a model.";
    const keys = { ...this.data.keys };
    const typed = key?.trim();
    if (m.env && typed) {
      if (!this.safe.isEncryptionAvailable()) return "This computer has no secure place to keep the key.";
      if (/[^\x21-\x7e]/.test(typed) || (await refused(m, typed))) return `${m.name} didn't accept that key. Copy it again and paste the whole thing.`;
      keys[model] = this.safe.encryptString(typed).toString("base64");
    }
    if (m.env && !keys[model]) return `Paste your ${m.name} key to continue.`;
    // `record` is written down too: a missing one means an older install.
    this.save({ model, keys, agreed: m.env ? m.name : null, uses: null, record: this.get("record") });
    // A speed this key has no model for steps down to one it has.
    for (const speed of new Set([this.get("speed"), "balanced", "fast"])) if (!(await this.setSpeed(speed))) return;
  }
  /** An error to show, or nothing. */
  async setSpeed(speed) {
    const m = this.model;
    if (!m?.models) return void this.save({ speed, uses: null });
    let key;
    try {
      key = this.#key(this.data.model);
    } catch {
      return "The saved key can't be read any more. Paste it again.";
    }
    const uses = speed === "fast" ? m.models.fast[0] : await usable(m, m.models[speed], key);
    if (!uses) return `Your ${m.name} key can't use ${m.models[speed][0]} yet.`;
    this.save({ speed, uses });
  }
  /** An error to show, or nothing. */
  async set(name, value) {
    if (!Object.hasOwn(CHOICES, name) || !fits(CHOICES[name], value)) return "That didn't fit.";
    if (name === "speed") return this.setSpeed(value);
    this.save({ [name]: value });
  }
  /** The key that hears and speaks, when one does and the user wants it to.
   * Throws when the system won't hand it back. */
  get speechKey() {
    return this.get("speech") === "cloud" && Object.hasOwn(SPEECH, this.data.model ?? "") ? this.#key(this.data.model) : null;
  }
  /** Whether Paraglide may use this computer, not only show what it would do. */
  get acts() {
    return STAYS && Boolean(this.model?.env);
  }
  /** What plans now, by its own name. */
  get uses() {
    return this.data.uses ?? this.model?.models?.[this.get("speed")].at(-1);
  }
  /** Throws when the system won't hand the key back. */
  engineOptions() {
    const { models, env, decider, quick, careful, stt } = this.model ?? MODELS.demo;
    const key = this.#key(this.data.model);
    return {
      provider: models ? `${this.data.model}:${this.uses}` : "fake:demo",
      // The fast one is quick but gives up sooner: then the next one takes over.
      rescue: models && this.uses === models.fast[0] ? `${this.data.model}:${models.balanced[0]}` : undefined,
      direct: this.get("speed") === "fast" ? quick : careful, judge: quick, decider, stt: STAYS ? stt : undefined,
      keys: env && key ? { [env]: key } : {},
      // Many apps ignore clicks sent to them in the background, so the real
      // pointer is the default. Touching the mouse takes it back.
      mode: !this.acts ? "dry-run" : this.get("where") === "background" ? "background" : "drive",
      confirmations: this.get("ask") !== "never",
    };
  }
}
