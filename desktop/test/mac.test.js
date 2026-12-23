import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, realpathSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { makeMac, refused, safePath } from "../main/mac.js";

const home = realpathSync(mkdtempSync(join(tmpdir(), "home-")));
for (const d of ["Desktop", "Documents", "Library", ".ssh"]) mkdirSync(join(home, d));
for (const f of ["Desktop/budget.xlsx", "Desktop/run.command", "Library/x.pdf", ".ssh/id"]) writeFileSync(join(home, f), "");
symlinkSync("/etc/hostname", join(home, "Desktop/link.txt"));
symlinkSync(join(home, "Desktop/run.command"), join(home, "Desktop/plan.pdf"));

function made(answers = {}, secret = false) {
  const calls = [];
  const mac = makeMac({
    home,
    now: () => new Date(2026, 11, 23, 9, 5, 7),
    script: async (s) => (calls.push(s), s.startsWith("get") ? "55, false" : s.includes("application process") ? "Finder, Notes, zoom.us, Electron" : ""),
    ran: async (...a) => (calls.push(a.join(" ")), answers[a[0]] ?? ""),
    electron: {
      nativeTheme: { shouldUseDarkColors: false },
      clipboard: { readText: () => "copied", has: () => secret },
      shell: { openPath: async (p) => (calls.push(p), "") },
    },
  });
  return { mac, calls };
}

test("each order runs its own fixed command, and tells how it was", async () => {
  const { mac, calls } = made();
  assert.equal(await mac("volume", "30"), "55");
  assert.equal(await mac("mute", "on"), "off");
  assert.equal(await mac("dark", "on"), "off");
  assert.equal(await mac("clipboard"), "copied");
  assert.equal(await mac("screenshot"), "Screenshot 2026-12-23 at 09.05.07.png on the desktop");
  assert.deepEqual(calls.filter((c) => !c.startsWith("get")), [
    "set volume output volume 30",
    "set volume output muted true",
    'tell application "System Events" to tell appearance preferences to set dark mode to true',
    `/usr/sbin/screencapture -x ${home}/Desktop/Screenshot 2026-12-23 at 09.05.07.png`,
  ]);
  const { mac: m } = made({ "/usr/bin/pmset": " -InternalBattery-0 (id=1)\t72%; discharging; 4:10 remaining present: true" });
  assert.match(await m("status"), /^volume 55 of 100; dark mode off; battery 72%, discharging; \d+ GB free on the disk; open: Notes, zoom.us$/);
});

test("only an app that is open is closed, and never this one", async () => {
  const { mac, calls } = made();
  await mac("quit", "notes");
  assert.match(calls.at(-1), /tell application "Notes" to quit/);
  for (const n of ["Electron", "Finder", "Mail", 'Notes" to quit\ndo shell script "id', undefined]) await assert.rejects(mac("quit", n), /is not open/);
});

test("a password that was copied stays where it is", async () => {
  await assert.rejects(made({}, true).mac("clipboard"), /secret/);
});

test("a refusal of macOS says where to allow it", () => {
  assert.match(refused({ stderr: "execution error: Not authorized to send Apple events to System Events. (-1743)" }), /Automation/);
  assert.match(refused({ killed: true, message: "x" }), /permission/);
});

test("nothing else gets through", async () => {
  const { mac, calls } = made();
  for (const [what, value] of [["volume", '30" & (do shell script "id")'], ["volume", "300"], ["volume", undefined], ["dark", "true"], ["shell", "id"], ["constructor", ""], ["__proto__", ""]])
    await assert.rejects(mac(what, value), Error, what);
  assert.deepEqual(calls, []);
});

test("only files of theirs are opened, and no programs", async () => {
  const { mac, calls } = made();
  await mac("open", "Desktop/budget.xlsx");
  assert.deepEqual(calls, [join(home, "Desktop/budget.xlsx")]);
  for (const p of ["Desktop/run.command", "Desktop/plan.pdf", "Desktop/link.txt", "Library/x.pdf", ".ssh/id", "Desktop/../.ssh/id", "../x", "/etc/passwd", "Desktop", "Desktop/none.pdf"])
    assert.throws(() => safePath(p, home), Error, p);
});
