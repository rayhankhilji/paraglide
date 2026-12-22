// macOS keeps Control+Space for itself when someone types in more than one
// language: it switches between them, and an app that asks never hears it.
import { execFileSync } from "node:child_process";
import { homedir } from "node:os";
import { join } from "node:path";

const PREVIOUS_INPUT_SOURCE = "60";
const read = (domain, key) => {
  try {
    return JSON.parse(execFileSync("plutil", ["-extract", key, "json", "-o", "-", join(homedir(), "Library/Preferences", `${domain}.plist`)], { encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }));
  } catch {
    return null; // never changed, so not written down
  }
};

export function switchesInput(platform = process.platform, look = read) {
  if (platform !== "darwin") return false;
  const sources = look("com.apple.HIToolbox", "AppleEnabledInputSources") ?? [];
  if (sources.filter((s) => ["Keyboard Layout", "Input Mode"].includes(s.InputSourceKind)).length < 2) return false;
  const key = look("com.apple.symbolichotkeys", `AppleSymbolicHotKeys.${PREVIOUS_INPUT_SOURCE}`);
  return key?.enabled !== false && key?.enabled !== 0;
}
