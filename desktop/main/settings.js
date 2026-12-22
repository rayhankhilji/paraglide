// What the user chose. Keys go through the system's own secret store.
import { existsSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import electron from "electron";
import { STAYS } from "./engine.js";

const { net, safeStorage } = electron;

// spec: what plans. decider: what judges a click before it happens; without
// one, the offline word list would ask about nearly every click on screen.
export const MODELS = {
  anthropic: {
    name: "Anthropic", spec: "anthropic:claude-haiku-5-5", decider: "structured:anthropic:claude-haiku-5-5", env: "ANTHROPIC_API_KEY",
    hint: "sk-ant-…", page: "https://platform.claude.com/settings/keys",
    check: ["https://api.anthropic.com/v1/models", (key) => ({ "x-api-key": key, "anthropic-version": "2023-06-01" })],
  },
  openai: {
    name: "OpenAI", spec: "openai:gpt-6-luna", decider: "openai:gpt-6-luna", env: "OPENAI_API_KEY",
    stt: "openai:gpt-4o-mini-transcribe", live: "openai-realtime:gpt-realtime-2.1",
    hint: "sk-…", page: "https://platform.openai.com/api-keys",
    check: ["https://api.openai.com/v1/models", (key) => ({ authorization: `Bearer ${key}` })],
  },
  openrouter: {
    name: "OpenRouter", spec: "openrouter:anthropic/claude-haiku-5.5", decider: "structured:openrouter:anthropic/claude-haiku-5.5", env: "OPENROUTER_API_KEY",
    hint: "sk-or-…", page: "https://openrouter.ai/settings/keys",
    check: ["https://openrouter.ai/api/v1/key", (key) => ({ authorization: `Bearer ${key}` })],
  },
  demo: { name: "Demo", spec: "fake:demo" },
};

/** Whether the company takes this key. Being offline is not the key's fault. */
async function refused(m, key) {
  const [url, headers] = m.check;
  try {
    const { status } = await net.fetch(url, { headers: headers(key), signal: AbortSignal.timeout(8000) });
    return status === 401 || status === 403;
  } catch {
    return false;
  }
}

export class Settings {
  constructor(path) {
    this.path = path;
    try {
      this.data = existsSync(path) ? JSON.parse(readFileSync(path, "utf8")) : {};
    } catch {
      this.data = {};
    }
  }
  save(change) {
    Object.assign(this.data, change);
    writeFileSync(`${this.path}.new`, JSON.stringify(this.data), { mode: 0o600 });
    renameSync(`${this.path}.new`, this.path);
  }
  /** The chosen model's entry, or nothing yet. */
  get model() {
    return Object.hasOwn(MODELS, this.data.model ?? "") ? MODELS[this.data.model] : undefined;
  }
  /** An error to show, or nothing. */
  async setModel(model, key) {
    const m = Object.hasOwn(MODELS, model) && MODELS[model];
    if (!m) return "Pick a model.";
    const keys = { ...this.data.keys };
    const typed = key?.trim();
    if (m.env && typed) {
      if (!safeStorage.isEncryptionAvailable()) return "This computer has no secure place to keep the key.";
      if (/[^\x21-\x7e]/.test(typed) || (await refused(m, typed))) return `${m.name} didn't accept that key. Copy it again and paste the whole thing.`;
      keys[model] = safeStorage.encryptString(typed).toString("base64");
    }
    if (m.env && !keys[model]) return `Paste your ${m.name} key to continue.`;
    this.save({ model, keys, agreed: m.env ? m.name : null });
  }
  /** Whether Paraglide may use this computer, not only show what it would do. */
  get acts() {
    return STAYS && Boolean(this.model?.env);
  }
  /** Throws when the system won't hand the key back. */
  engineOptions() {
    const { spec, env, decider, stt } = this.model ?? MODELS.demo;
    const sealed = this.data.keys?.[this.data.model];
    return {
      provider: spec, decider, stt: STAYS ? stt : undefined,
      keys: env && sealed ? { [env]: safeStorage.decryptString(Buffer.from(sealed, "base64")) } : {},
      // Many apps ignore clicks sent to them in the background, so
      // Paraglide uses the real pointer. Touching the mouse takes it back.
      mode: this.acts ? "drive" : "dry-run",
    };
  }
}
