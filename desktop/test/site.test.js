import assert from "node:assert/strict";
import { test } from "node:test";
import { route } from "../main/site.js";

test("only EcoGPT opens in the app", () => {
  for (const [url, to] of [
    ["https://ecogpt.com/drive", "app"],
    ["https://api.ecogpt.com/x", "app"],
    ["https://ecogpt.com.evil.io/", "browser"],
    ["https://notecogpt.com/", "browser"],
    ["https://accounts.google.com/o/oauth2", "sign-in"],
    ["mailto:someone", "browser"],
    ["http://ecogpt.com/", null],
    ["file:///etc/passwd", null],
    ["javascript:alert(1)", null],
  ]) assert.equal(route(url), to, url);
});
