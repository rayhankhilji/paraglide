// ecogpt.com in the main window. The site is the app; this only decides what
// may open inside it and what goes to the browser.
import electron from "electron";

const { shell } = electron;

export const HOME = process.env.ECOGPT_URL ?? "https://ecogpt.com/";
const OWN = /(^|\.)ecogpt\.com$/;
const SIGN_IN = new Set(["accounts.google.com", "appleid.apple.com", "login.microsoftonline.com", "login.live.com"]);

/** "app", "sign-in" or "browser"; null for anything that must not open at all. */
export function route(url) {
  let u;
  try {
    u = new URL(url);
  } catch {
    return null;
  }
  if (u.protocol === "mailto:") return "browser";
  if (u.protocol !== "https:" && u.origin !== new URL(HOME).origin) return null;
  if (OWN.test(u.hostname) || u.origin === new URL(HOME).origin) return "app";
  return SIGN_IN.has(u.hostname) ? "sign-in" : "browser";
}

const ALLOWED = new Set(["media", "clipboard-sanitized-write", "clipboard-read", "notifications", "fullscreen"]);

export function guard(contents, session) {
  contents.setWindowOpenHandler(({ url }) => {
    const to = route(url);
    if (to === "browser") shell.openExternal(url);
    if (to === "app") contents.loadURL(url);
    return to === "sign-in"
      ? { action: "allow", overrideBrowserWindowOptions: { width: 480, height: 680, autoHideMenuBar: true } }
      : { action: "deny" };
  });
  contents.on("did-create-window", (win) => win.webContents.setWindowOpenHandler(({ url }) => {
    if (route(url)) shell.openExternal(url);
    return { action: "deny" };
  }));
  contents.on("will-navigate", (event) => {
    const to = route(event.url);
    if (to === "app" || to === "sign-in") return;
    event.preventDefault();
    if (to === "browser") shell.openExternal(event.url);
  });
  const own = (url) => route(url) === "app";
  session.setPermissionRequestHandler((_c, permission, done, d) => done(ALLOWED.has(permission) && own(d.requestingUrl)));
  session.setPermissionCheckHandler((_c, permission, origin) => ALLOWED.has(permission) && own(origin));
}
