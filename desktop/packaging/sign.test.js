import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, relative } from "node:path";
import { test } from "node:test";
import { entitlements, machoType, sign, signingOrder } from "./sign.js";

const macho = (type) => {
  const b = Buffer.alloc(32);
  b.writeUInt32LE(0xfeedfacf, 0);
  b.writeUInt32LE(type, 12);
  return b;
};
const universal = (type) => {
  const b = Buffer.alloc(64);
  b.writeUInt32BE(0xcafebabe, 0);
  b.writeUInt32BE(1, 4);
  b.writeUInt32BE(64, 16);
  return Buffer.concat([b, macho(type)]);
};
const PROGRAM = macho(2);
const LIBRARY = macho(6);

function app(t) {
  const root = mkdtempSync(join(tmpdir(), "sign-test-"));
  t.after(() => rmSync(root, { recursive: true }));
  const top = join(root, "EcoGPT.app");
  const put = (path, data) => (mkdirSync(dirname(join(top, path)), { recursive: true }), writeFileSync(join(top, path), data));
  put("Contents/MacOS/EcoGPT", PROGRAM);
  put("Contents/Frameworks/EcoGPT Helper (GPU).app/Contents/MacOS/EcoGPT Helper (GPU)", PROGRAM);
  put("Contents/Frameworks/Core.framework/Versions/A/Core", LIBRARY);
  put("Contents/Frameworks/Core.framework/Versions/A/Helpers/crash", PROGRAM);
  put("Contents/Resources/app.asar", "not a program, but long enough");
  put("Contents/Resources/engine/paraglide-client", PROGRAM);
  put("Contents/Resources/engine/python/bin/python3.12", PROGRAM);
  put("Contents/Resources/engine/python/lib/x/_x.so", universal(8));
  put("Contents/Resources/engine/python/lib/x/x.pyc", Buffer.concat([Buffer.from([0xcb, 0x0d, 0x0d, 0x0a]), Buffer.alloc(20)]));
  symlinkSync("python3.12", join(top, "Contents/Resources/engine/python/bin/python3"));
  symlinkSync("A", join(top, "Contents/Frameworks/Core.framework/Versions/Current"));
  return top;
}

function calls(top, how) {
  const seen = [];
  sign(top, how, (args) => {
    const at = args.findIndex((a) => a.startsWith(top));
    const plist = args[args.indexOf("--entitlements") + 1];
    seen.push({ flags: args.slice(0, at), paths: args.slice(at).map((p) => relative(top, p)), ents: args.includes("--entitlements") ? readFileSync(plist, "utf8") : "" });
  });
  return seen;
}

test("only programs and libraries are Mach-O", (t) => {
  const top = app(t);
  assert.equal(machoType(join(top, "Contents/MacOS/EcoGPT")), 2);
  assert.equal(machoType(join(top, "Contents/Resources/engine/python/lib/x/_x.so")), 8);
  assert.equal(machoType(join(top, "Contents/Resources/engine/python/lib/x/x.pyc")), 0);
  assert.equal(machoType(join(top, "Contents/Resources/app.asar")), 0);
});

test("everything inside is signed before what holds it, and once", (t) => {
  const top = app(t);
  const order = signingOrder(top).flat().map((i) => relative(top, i.path));
  assert.equal(new Set(order).size, order.length);
  assert.deepEqual([...order].sort(), ["", "Contents/Frameworks/Core.framework", "Contents/Frameworks/Core.framework/Versions/A/Helpers/crash",
    "Contents/Frameworks/EcoGPT Helper (GPU).app", "Contents/Resources/engine/paraglide-client",
    "Contents/Resources/engine/python/bin/python3.12", "Contents/Resources/engine/python/lib/x/_x.so"]);
  for (const [i, outer] of order.entries()) for (const inner of order.slice(i + 1)) assert.ok(outer && !inner.startsWith(`${outer}/`), `${outer} before ${inner}`);
});

test("ad hoc: hardened runtime, and every program may load the unsigned-team libraries", (t) => {
  for (const { flags, paths, ents } of calls(app(t), {})) {
    assert.deepEqual(flags.slice(0, 5), ["--force", "--options", "runtime", "--sign", "-"]);
    const program = paths.some((p) => /MacOS|bin\/|crash$|client$|\.app$|^$/.test(p));
    assert.equal(ents.includes("disable-library-validation"), program, paths.join());
  }
});

test("Developer ID: timestamped, and library validation stays on", (t) => {
  const all = calls(app(t), { identity: "Developer ID Application: X (T)" });
  assert.ok(all.every(({ flags }) => flags.join(" ").startsWith("--force --options runtime --timestamp --sign Developer ID Application: X (T)")));
  assert.ok(all.every(({ ents }) => !ents.includes("disable-library-validation")));
  assert.match(all.at(-1).ents, /allow-jit/);
});

test("the local identity comes with its keychain, and the client keeps its name", (t) => {
  const all = calls(app(t), { local: { sha: "ABC", keychain: "/k" } });
  assert.ok(all.every(({ flags }) => flags.slice(0, 5).join(" ") === "--force --keychain /k --sign ABC"));
  const [client] = all.filter(({ paths }) => paths[0].endsWith("paraglide-client"));
  assert.deepEqual([client.paths.length, client.flags.slice(-2)], [1, ["--identifier", "com.ecogpt.desktop.paraglide"]]);
});

test("the added entitlement lands inside the dictionary", () => {
  assert.match(entitlements("<dict>\n</dict>", true), /<dict>\n\s*<key>[^<]*<\/key><true\/>\n<\/dict>/);
  assert.equal(entitlements("<dict>\n</dict>", false), "<dict>\n</dict>");
});
