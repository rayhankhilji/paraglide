<h1 align="center">
  <img src="app/Resources/Globe.png" alt="" width="88"><br>
  Paraglide
</h1>

Say what you want done and Paraglide does it on your screen. It works with any model, runs on macOS 14+ (Apple silicon), and has Windows and Linux previews (their drive modes and the Wayland portals have only been tested with fakes). A fork of [walidboulanouar/freefall](https://github.com/walidboulanouar/freefall), MIT.

## EcoGPT for the desktop

`desktop/` is an Electron app: ecogpt.com in its own window, with Paraglide on **⌃Space** from anywhere and **⌃⇧Space** hands-free. Speed, confirmations, background work and the rest are under the sliders button.

```bash
make ecogpt  # macOS: builds, signs, installs and opens EcoGPT.app
```

It opens apps and sites by name itself, with no model. For the rest it takes an Anthropic, OpenAI or OpenRouter key and drives your real mouse. Speech to text runs on the Mac; an OpenAI key adds live conversation. On Windows and Linux it only shows what it would do:

```bash
make venv && cargo build --release --manifest-path clients/Cargo.toml
cd desktop && npm ci && npm start
```

## Install

Needs the Xcode Command Line Tools (`xcode-select --install`) and Python 3.11+ or [uv](https://docs.astral.sh/uv/).

```bash
make app && open app/build/Paraglide.app
```

The app asks for permissions, a model and its key, says what it will send and to whom, then shows a dry run. No key yet? Pick **Demo**. Hold **⌃Space** and talk, or type in the menu bar.

```bash
make demo      # scripted dry run in the terminal, no key
make doctor    # what is missing, and how to fix it
```

Intel Macs are not supported: `cryptography` ships no wheel for them.

## Modes

| Mode | What it does | Your pointer |
|---|---|---|
| Dry-run (CLI default) | Shows where it would act, posts nothing | untouched |
| Background (app default) | Works inside the target app through Accessibility | never moves |
| Drive (opt-in in Settings) | Uses the real mouse and keyboard; touch them to take over | moves |
| Guide | Explains, points and draws; never acts | never moves |

**Esc twice stops everything.** Sending, deleting, paying and entering credentials ask first.

## What is fast

- "Scroll down", "next tab", "press cmd+t", "open Safari": no model call.
- "Click the Search button", "type Jev into the search field, then press Search": no model call when exactly one visible element has that name.
- Anything else goes to the planner, which acts on each line as it streams.

`make bench-speed` measures all three offline.

## What leaves your computer

| Who gets it | What | When |
|---|---|---|
| Your model | Newest frame, task, accessibility text, your notes for the app in use | Each planning turn |
| The safety checker (`--decider`) | The action and a frame | Per click or typed text |
| Speech-to-text (`--stt`) | Your push-to-talk audio, when you let go of the keys (`stt_early = "on"` sends it at each pause: faster, but Esc no longer holds it back) | Per request |
| Live model | Voice and screen | While Live is on |

Private mode shares one app instead of the whole screen. Password field values are never read. No telemetry. A local model and local speech keep everything on your computer. Limits: [SECURITY.md](SECURITY.md).

## Models

`--provider vendor:model`, with the key in the environment (`.env.example`) or the app's Settings:

`openai` `anthropic` `gemini` `openrouter` `deepseek` `vercel` `chatgpt` (your ChatGPT plan through the Codex CLI) `ollama` `lmstudio` `vllm` `openai-compatible` `openai-realtime` `gemini-live` `gemini-computer-use`

```bash
paraglide run --dry-run --text "search for Jev" --provider openrouter:anthropic/claude-haiku-5.5
paraglide run --live --text "search for Jev"     # acts, after you confirm
paraglide speech-model install parakeet:v3       # speech-to-text on this computer
```

Settings live in `~/.config/paraglide/config.toml`; every field is in `src/paraglide/config.py`.

## Voice that stays on your Mac

`--stt whisper-local` sends audio only to a [whisper.cpp](https://github.com/ggml-org/whisper.cpp) server on this computer:

```bash
whisper-server --host 127.0.0.1 --port 8178 --inference-path /v1/audio/transcriptions -l auto -m ggml-base.bin
paraglide doctor --stt whisper-local
```

Use a multilingual model (not `.en`) for other languages. `--stt-language es` names yours.

## Live mode (preview)

One realtime model hears you, watches the screen and acts while you talk, through the same safety gate. Turn on **Live** in the app. `live_provider` picks the model: `gemini-live:<model>` or `openai-realtime:<model>`.

## Use it from other agents (MCP)

```bash
claude mcp add paraglide -- paraglide mcp
```

Over HTTP: set `PARAGLIDE_MCP_TOKEN` to a random secret, run `paraglide mcp --http 127.0.0.1:8766`, and send it as a bearer token to `/mcp`.

## Pointer lane (optional)

`PARAGLIDE_POINTER=dexter` with `PARAGLIDE_DEXTER_URL` hands pointing to a [Dexter-1](https://github.com/Steelman-Labs/dexter) server you run (Apache 2.0, not bundled). It gets frames of the target app; use `wss://` for a remote one.

## Contributing

[AGENTS.md](AGENTS.md), for people and agents. `make test-clients` tests the Windows and Linux clients on any OS. [MIT](LICENSE).
