import assert from "node:assert/strict";
import { chmodSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { wanted } from "../main/apps.js";
import { clean } from "../main/log.js";
import { switchesInput } from "../main/keys.js";
import { Ear } from "../main/voice.js";

test("only a plain request to open something skips the model", () => {
  for (const [text, name] of [["open Spotify", "spotify"], ["Can you open spotify please?", "spotify"], ["launch the Notes app", "notes"], ["go to youtube.com", "youtube.com"]]) {
    assert.equal(wanted(text)?.name.toLowerCase(), name, text);
  }
  assert.equal(wanted("open Spotify and play some jazz")?.name.toLowerCase(), "spotify");
  assert.ok(wanted("open Spotify and play some jazz").more, "the rest still goes to the model");
  for (const text of ["what is the weather", "reopen the ticket", "email Sam"]) assert.equal(wanted(text), null, text);
});

/** A stand-in for the client's `listen`. */
function client(body) {
  const path = join(mkdtempSync(join(tmpdir(), "ear-")), "client");
  writeFileSync(path, `#!${process.execPath}\n${body}`);
  chmodSync(path, 0o755);
  return path;
}
const ear = (path) => {
  const said = [];
  return new Promise((ok) => {
    const e = new Ear(path, ["Notes"], { heard: (text, final) => (said.push(text), final && ok(said)), failed: (why) => ok(why) });
    e.hear(new Int16Array(4).buffer);
    e.finish();
  });
};

test("speech arrives word by word, then whole", { skip: process.platform === "win32" }, async () => {
  assert.deepEqual(await ear(client(`process.stdin.resume().on("end", () => { console.log('{"partial":"open"}'); console.log('{"final":"open Notes"}'); });`)), ["open", "open Notes"]);
  assert.equal(await ear(client(`console.log('{"error":"denied"}')`)), "denied");
  assert.equal(await ear(client("process.exit(3)")), "unsupported");
});

test("Control+Space is left to macOS when it switches languages", () => {
  const mac = (sources, key) => switchesInput("darwin", (domain) => (domain.endsWith("HIToolbox") ? sources : key));
  const [us, fr, emoji] = [{ InputSourceKind: "Keyboard Layout" }, { InputSourceKind: "Keyboard Layout" }, { InputSourceKind: "Non Keyboard Input Method" }];
  assert.equal(mac([us, emoji], null), false);
  assert.equal(mac([us, fr], null), true);
  assert.equal(mac([us, fr], { enabled: false }), false);
  assert.equal(mac(null, null), false);
  assert.equal(switchesInput("linux"), false);
});

test("the log keeps what went wrong and drops what was typed", () => {
  assert.equal(clean('cmd c_1 FAIL type "my \\"secret\\" text"  via=none error=stale_target'), 'cmd c_1 FAIL type "…"  via=none error=stale_target');
  assert.equal(clean('say "half a li'), 'say "…"');
});
