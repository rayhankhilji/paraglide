"""The last recorded tasks as something to read: what was asked, what the model
saw and wrote, what each line did, and where the time went.

    python -m paraglide.story RUNS_DIR [HOW_MANY]
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

from .telemetry import RunRecordError, iter_run

LATEST = 5
NO_MATTER = {"head_start", "repeat_skipped", "timing", "session"}


def _ms(v) -> str:
    return "-" if v is None else f"{v / 1000:.1f} s" if v >= 1000 else f"{v:.0f} ms"


def _step(t: dict) -> str:
    extra, clocks = t.get("extra") or {}, t.get("clocks") or {}
    went = [f"asked to run at {t['dispatched_t']:.1f}" if t.get("dispatched_t") else "never ran"]
    if clocks.get("app_response") is not None:
        went.append(f"screen changed after {_ms(clocks['app_response'])}")
    # What else is known: how it was sent, what refused it, how long it waited.
    went += [f"{k}={str(v)[:120]}" for k, v in extra.items() if v not in (None, "", False, [], {})]
    return f"    {t['turn']}.{t['index']} {t['command']}\n        " + ", ".join(went)


def task(events: list[dict]) -> str:
    """One task, from its first event to its last."""
    first, begun = events[0], events[0]["t"]
    out = [f"{first.get('text') or first.get('instant') or 'task'}  ({first.get('mode')})"]
    if first.get("wall"):
        out.append(time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(first["wall"])))
    writing = checking = 0.0
    for e in events[1:]:
        at, kind = f"  [{e['t'] - begun:6.1f}]", e["type"]
        if kind == "turn":
            out.append(
                f"{at} TURN {e['turn']}: {e.get('provider')} looks at {e.get('image') or 'the screen'}, {e.get('elements')} elements"
            )
            out += ["        " + line for line in str(e.get("context") or "").splitlines()]
        elif kind == "turn_done":
            took = e.get("wrote_ms")
            writing += took or 0
            out.append(
                f"{at} it wrote, first word after {_ms(e.get('ttft_ms'))}, all after {_ms(took)} "
                f"({e.get('input_tokens')} tokens in, {e.get('output_tokens')} out):"
            )
            out += ["        > " + line for line in str(e.get("text") or "").splitlines()]
        elif kind == "decision":
            checking += e.get("ms") or 0
            said = ", ".join(f"{a.get('name')}={a.get('probability', a.get('choice'))}" for a in e.get("answers") or [])
            out.append(f"{at} check {said} ({_ms(e.get('ms'))}, {e.get('backend')})")
        elif kind == "said":
            out.append(f"{at} {e['text']}")
        elif kind == "run_done":
            out.append(f"{at} ENDED {e.get('status')}: {e.get('summary') or ''} {e.get('error') or ''}".rstrip())
        elif kind not in NO_MATTER:
            out.append(f"{at} {kind} " + " ".join(f"{k}={v}" for k, v in e.items() if k not in ("t", "type")))
    steps = [_step(e) for e in events if e["type"] == "timing"]
    if steps:
        out += ["  STEPS", *steps]
    out.append(
        f"  TIME {events[-1]['t'] - begun:.1f} s in all, the model wrote for {_ms(writing)}, "
        f"checks took {_ms(checking)} (some of it at the same time)"
    )
    return "\n".join(out)


def tell(runs: Path, latest: int = LATEST) -> str:
    """The newest `latest` tasks in a folder of runs, the newest last."""
    told: list[str] = []
    logs = [(p.stat().st_mtime, p) for p in runs.glob("*.jsonl") if p.is_file()]
    for _, path in sorted(logs, reverse=True):
        found: list[list[dict]] = []
        try:
            for e in iter_run(path):
                if e["type"] == "task_start":
                    found.append([])
                if found:
                    found[-1].append(e)
        except (RunRecordError, OSError):
            pass  # the line it was writing: what came before it counts
        told = [task(f) for f in found] + told
        if len(told) >= latest:
            break
    return "\n\n".join(told[-latest:])


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__, file=sys.stderr)
        return 2
    text = tell(Path(argv[0]), int(argv[1]) if len(argv) > 1 else LATEST)
    print(text or "Nothing recorded yet. In EcoGPT, turn on Settings > Detailed log, then run a task.")
    return 0 if text else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
