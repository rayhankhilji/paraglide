// Shows that a built EcoGPT can start what is inside it: its own Electron, the
// brain on the bundled Python, and the client. Run by the app itself:
//   ELECTRON_RUN_AS_NODE=1 EcoGPT.app/Contents/MacOS/EcoGPT packaging/check.js EcoGPT.app/Contents/Resources
import { spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { join, resolve, sep } from "node:path";
import { pathToFileURL } from "node:url";

const fail = (why) => { console.error(`FAIL: ${why}`); process.exit(1); };
const resources = resolve(process.argv[2]);
const { version } = JSON.parse(readFileSync(join(resources, "app.asar/package.json"), "utf8"));
const { Engine, locate } = await import(pathToFileURL(join(resources, "app.asar/main/engine.js")));

const paths = locate(resources, "/nowhere");
for (const part of ["python", "client"]) if (!paths[part]?.startsWith(resources + sep)) fail(`no ${part} inside the app`);
const run = (command, ...args) => {
  const r = spawnSync(command, args, { encoding: "utf8", timeout: 60_000 });
  return { said: `${r.stdout ?? ""}${r.stderr ?? ""}`.trim(), ended: r.error?.message ?? r.signal ?? `status ${r.status}` };
};

const brain = run(paths.python, "-P", "-B", "-m", "paraglide.cli", "--version");
if (brain.said !== `paraglide ${version}`) fail(`the app is ${version}, the brain (${brain.ended}) says: ${brain.said.slice(-600)}`);
console.log(`   brain:  ${brain.said}`);
const client = run(paths.client, "--help");
if (!client.said.includes("usage:")) fail(`the client (${client.ended}) says: ${client.said.slice(-600)}`);
console.log("   client: answers");

const engine = new Engine(paths);
engine.on("line", (l) => said.push(l));
const said = [];
const up = await engine.warm({ provider: "fake:demo", keys: {} });
engine.stop();
if (!up) fail(`the brain did not start:\n${said.slice(-10).join("\n")}`);
console.log("   engine: starts");
process.exit(0);
