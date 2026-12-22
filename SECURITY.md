# Security

Paraglide sees your screen and, outside dry-run, controls your mouse and keyboard.

Report vulnerabilities privately through a GitHub security advisory on this repository, not in a public issue.

## Known limits

- **Password fields.** The Mac app covers the focused password field in every frame and sends no frame when it cannot tell. Other password fields are hidden on a best-effort basis (a scan at most every half second). Chrome and other Chromium browsers are best effort too: that path has not been checked on a real Mac. Fields an app does not report to Accessibility, custom controls, and `paraglide run`'s own capture are not covered.
- **Your screen goes to the model you pick**, and to the decision model for risk checks. Use a local model if that is not acceptable.
- **Logs.** `runs/*.jsonl` holds prompts, typed text and model output. Keep it private. The EcoGPT app records the last 20 sessions this way, with the screenshots the model saw, unless Settings > Detailed log is off.
- **Windows.** Esc twice may not reach Paraglide while a window running as administrator has focus.
- **MCP over HTTP.** Anyone with the bearer token can use the brain and see screen images.
