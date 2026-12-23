<img src="docs/media/hero.webp" alt="Two Paraglide panels: a savings chart with sliders, and today's mail with drafted replies ready to send" width="100%">

# Paraglide

Paraglide is the part of EcoGPT that uses your computer. Press **⌃Space** and say what you need. It works out of sight in your apps, then draws you a small panel with what matters, which you can edit, drag and press.

**[Download EcoGPT for Mac](../../releases/latest)** (Apple silicon, macOS 14 or later)

<img src="docs/media/bill.webp" alt="Asking to split a dinner bill, then dragging the sliders to change the number of people and the tip" width="100%">

<sub>A live run on Balanced, at the speed it ran. The mail in the pictures is made up.</sub>

## What you can ask

- "What needs me today?" Mail, calendar and reminders on one panel, with replies drafted. Change a word and press Send.
- "Compare the MacBook Air and the XPS 13, I travel a lot." It looks them up and puts them side by side.
- "Show me what 200 a month becomes over 30 years." Drag the sliders and the chart follows.
- "Play something funny on Spotify." It plays, with the controls in front of you.
- "Put dentist on Thursday at 3."
- "Every weekday at 8, read me my day." It does so by itself while EcoGPT is open. "Make it quarter past" and "stop doing that" work too.
- "When was I last at the dentist?" It searches your calendar, mail, sent mail, reminders and folders as far back as they go.
- "Put my last download in a new folder called Taxes in Documents."
- "Turn on dark mode", "how's my battery?", "quit everything except Safari", "lock the screen".
- "Where do I turn on Low Power Mode?" It points at the switch.

Then keep going: "make it shorter", "drop the invoice one", "now the other one". Buttons and sliders on a panel work at once, without asking the model again.

The bar opens listening. Start typing instead and it becomes a text box. What you say is answered aloud; what you type is answered silently. For hands-free, press **⌃⇧Space** and talk. It leaves alone what you say to other people, waits when you stop in the middle of a sentence, and goes quiet when you talk over it. While you are still talking it sends and deletes nothing. If you name somebody who is not in your contacts and somebody else only sounds like them, it asks before anything goes out. Say "goodbye" when you're finished.

## How it gets things done

Spotify, Music, Notes, Reminders, Calendar, Mail, Messages, Contacts, Finder, Safari, Chrome and a few others take orders directly, so Paraglide tells them what to do instead of clicking through their windows. macOS asks you once for each app. Everything else it does by looking at the screen and using the mouse and keyboard, as you would.

<img src="docs/media/calendar.gif" alt="Paraglide filling in a new calendar event from one request" width="100%">

<sub>A recorded run on a demo page, from before the bar moved to the bottom of the screen.</sub>

## Staying in charge

<img src="docs/media/question.webp" alt="Paraglide asking before it sends an email, with the address it goes to" width="100%">

**Esc twice stops everything**, from any app. Moving your mouse takes it back.

| Setting | Choices |
|---|---|
| Speed | Fast is cheapest and makes more mistakes. Balanced is the default. Thorough is the most careful and the slowest. |
| Before it acts | Ask before sending, deleting or paying, or always allow. |
| Where it works | With your pointer, or in the background while you keep working. Some apps ignore background clicks. |

<img src="docs/media/settings.png" alt="The Paraglide settings in EcoGPT" width="100%">

## Set up

<img src="docs/media/main.png" alt="The EcoGPT window, with the Paraglide button at the top right" width="100%">

1. Open the DMG and drag EcoGPT to Applications.
2. Paste an Anthropic, OpenAI or OpenRouter key. You pay that company for what you use; there is no Paraglide account.
3. Allow Screen Recording and Accessibility. macOS asks once for each.

The [release page](../../releases/latest) says what to click if macOS stops a build it doesn't know.

From source, with the Xcode Command Line Tools, Node and [uv](https://docs.astral.sh/uv/):

```bash
make ecogpt    # build, sign, install and open EcoGPT.app
```

## Where your data goes

From when you begin to ask until the task ends, the company whose key you use receives your request, a picture of the screen, the names of the buttons and fields on it, and what an app answers when Paraglide asks it something. What you copied is only read when you speak of it, and never when a password manager put it there. Looking something up on the web needs an OpenRouter key and sends the question there. There is no telemetry. Values in password fields are never read.

**With an OpenRouter key**, two more things go there. Several companies share the work: Claude plans your requests, run by Google or Anthropic, and in hands-free a small model (Qwen, run by Cerebras) helps to tell whether you were talking to Paraglide. On Fast, that small model plans too. And while Paraglide listens, the sound from your microphone goes to a speech service (AssemblyAI or Cohere), with the names in your contacts so that it spells them right; what Paraglide says is spoken by ElevenLabs. In hands-free it listens the whole time, so that is everything said in the room. To keep your voice on your Mac, choose **On this Mac** under Settings > Hearing and speaking. With an OpenAI key, speech goes to OpenAI. With an Anthropic key, it stays on your Mac.

**Detailed log** keeps your last 20 sessions on your Mac, with screenshots, for finding out what went wrong. It is off until you turn it on. The known gaps are in [SECURITY.md](SECURITY.md).

## How well it works

We put it to work on made-up Macs with live models, and code checks what is left on them: the right event at the right time, the mail to the right person, nothing else touched. Balanced, December 2026:

| | Runs | Right | Median | Slowest tenth |
|---|---|---|---|---|
| Typed, requests it was never adjusted to | 400 | 79% | 1.0 s | 2.7 s |
| Typed, the kinds of request it was built with | 1,092 | 99.2% | 1.0 s | 2.2 s |
| Spoken, those same kinds, hands-free, with other people talking in the room | 819 | 97.9% | 1.8 s from the last word to the first sound | 3.0 s |

The first row is the one to go by. Single requests come out right about nine times in ten there, long conversations with changes of mind about two times in three.

On 182 of the typed runs we also graded the version before this one. It took 6.7 s where this one takes 0.9 s, and got 92% right where this one gets 98%.

A whole day of requests in one go is the hardest: 11 of 12 typed, 4 of 9 spoken. One slip fails the day.

What needs the screen is slower. Eleven everyday tasks on test pages finished 44 of 44 times, with a median of 8 seconds.

The Macs were made up, the voices synthetic and the apps simulated, so expect lower numbers on yours. [`arena/`](arena/README.md) has the tasks, and runs them again.

## The engine by itself

It runs from the terminal too, with more providers, local models and an MCP server:

```bash
make venv && source .venv/bin/activate
paraglide run --dry-run --text "search for Jev" --provider openrouter:anthropic/claude-sonnet-5.6
paraglide doctor     # what is missing, and how to fix it
paraglide mcp        # its tools, for any MCP client
```

Settings are in `~/.config/paraglide/config.toml`; `src/paraglide/config.py` explains each one. Keys come from the environment, as listed in `.env.example`. The Windows and Linux clients are previews, and EcoGPT on those systems only shows what it would do.

### Speech recognition on this computer, for the command line

`--stt whisper-local` sends audio only to a [whisper.cpp](https://github.com/ggml-org/whisper.cpp) server on this computer:

```bash
whisper-server --host 127.0.0.1 --port 8178 --inference-path /v1/audio/transcriptions -l auto -m ggml-base.bin
paraglide doctor --stt whisper-local
```

### Live mode

A preview. One realtime model hears you, watches the screen and acts while you talk, behind the same safety checks. Set `live_provider` to `gemini-live:<model>` or `openai-realtime:<model>`.

### Pointer lane

`PARAGLIDE_POINTER=dexter` with `PARAGLIDE_DEXTER_URL` hands pointing to a [Dexter-1](https://github.com/Steelman-Labs/dexter) server you run. It gets frames of the target app; use `wss://` for a remote one.

## Working on it

| Folder | What is in it |
|---|---|
| `desktop/` | EcoGPT, the Electron app |
| `src/paraglide/` | The engine: planning, safety checks, providers |
| `app/` | The Mac client that sees the screen and clicks |
| `clients/` | The Windows and Linux clients |
| `protocol/` | The messages between them |

House rules and checks are in [CONTRIBUTING.md](CONTRIBUTING.md). MIT [licence](LICENSE).
