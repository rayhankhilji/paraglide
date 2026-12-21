// What the user chose. Keys go through the system's own secret store.
import { existsSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import electron from "electron";
import { STAYS } from "./engine.js";

const { safeStorage } = electron;

export const MODELS = {
  openai: { name: "OpenAI", spec: "openai:gpt-6-luna", env: "OPENAI_API_KEY", stt: "openai:gpt-4o-mini-transcribe" },
  anthropic: { name: "Anthropic", spec: "anthropic:claude-haiku-5-5", env: "ANTHROPIC_API_KEY" },
  gemini: { name: "Google", spec: "gemini:gemini-3.1-flash-lite", env: "GEMINI_API_KEY" },
  demo: { name: "Demo", spec: "fake:demo" },
};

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
  /** An error to show, or nothing. */
  setModel(model, key) {
    const m = MODELS[model];
    if (!m) return "Pick a model.";
    const keys = { ...this.data.keys };
    if (m.env && key?.trim()) {
      if (!safeStorage.isEncryptionAvailable()) return "This computer has no secure place to keep the key.";
      keys[model] = safeStorage.encryptString(key.trim()).toString("base64");
    }
    if (m.env && !keys[model]) return `Paste your ${m.name} key to continue.`;
    this.save({ model, keys, agreed: m.env ? m.name : null });
  }
  /** What turns speech into text, where talking works at all. */
  get stt() {
    return STAYS ? MODELS[this.data.model]?.stt : undefined;
  }
  /** Throws when the system won't hand the key back. */
  engineOptions() {
    const model = MODELS[this.data.model] ? this.data.model : "demo";
    const { spec, env } = MODELS[model];
    const sealed = this.data.keys?.[model];
    return {
      provider: spec,
      stt: this.stt,
      keys: env && sealed ? { [env]: safeStorage.decryptString(Buffer.from(sealed, "base64")) } : {},
      // Acting needs a real model and, so far, the macOS engine.
      mode: model === "demo" || !STAYS ? "dry-run" : "background",
    };
  }
}
