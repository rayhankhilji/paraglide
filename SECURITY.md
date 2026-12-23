# Security

Paraglide, the assistant in the EcoGPT app, sees your screen. Outside dry-run it also controls your mouse and keyboard.

## Report a problem

[Report it privately on GitHub](../../security/advisories/new), not in a public issue. Say which version and system you use and how to reproduce it. Leave out API keys and private screenshots.

## Known limits

- **Password fields.** On a Mac, Paraglide covers the focused password field and holds the frame when it cannot tell. Others are found by a scan at most every half second, so one can be missed. Fields an app does not report to Accessibility are not covered. The Windows and Linux clients and `paraglide run` do not cover password fields in screenshots.
- **Your screen goes to the model you pick**, and to the model that checks risky actions. Pick local models for both to keep it on your computer.
- **The microphone, with an OpenRouter key.** While Paraglide listens, sound goes to a speech service through OpenRouter, with names from your contacts. Hands-free listens all the time, to everybody in the room. What it takes to be meant for somebody else is not answered, but it was sent, to the speech service and to the models that decide who it was for. Settings > Hearing and speaking > On this Mac keeps the sound on your computer; the words still go to the models.
- **What you copied.** When you speak of it, Paraglide reads the clipboard and sends it to your model. It leaves out what a password manager marked as secret; a password copied from anywhere else is not marked.
- **Logs.** With Settings > Detailed log on, EcoGPT keeps the last 20 sessions on your computer, with typed text, model output and the screenshots the model saw. Turning it off deletes them. `paraglide run` writes `runs/*.jsonl`, with the same text and no screenshots. Keep these files private.
- **Windows.** Esc twice may not reach Paraglide while a window running as administrator has focus.
- **MCP over HTTP.** Anyone with the bearer token can use the brain and see screen images.
