"""Deny checks answer fast on adversarial input, whatever a model writes.

Every prefix with every unit in fixtures/safety/backtracking.json is repeated to
the 2,000-character `type` cap. Doubling the text may double the time, never
triple it, and the cap has an absolute bound. A child process runs the sweep
because Python cannot interrupt a running regex.
"""

import json
import subprocess
import sys
import time
from pathlib import Path

DATA = json.loads((Path(__file__).parent / "fixtures/safety/backtracking.json").read_text(encoding="utf-8"))
CAP_MS = 40.0  # the slowest linear search takes 2.5 to 10 ms, by machine
MAX_RATIO = 3.0  # linear is 2, quadratic is 4
FLOOR_MS = 0.5  # below this a timing is mostly noise
TRIES = 30  # best of: a busy machine makes single timings noisy


def _slow(check, text: str, half: str) -> str:
    """Why this check is too slow on this text, or nothing once a try is fast."""
    big = small = float("inf")
    for _ in range(TRIES):
        start = time.process_time()
        found = check(text)
        middle = time.process_time()
        same = bool(check(half)) == bool(found)  # a match ends early, so it does not compare
        end = time.process_time()
        big, small = min(big, (middle - start) * 1000), min(small, (end - middle) * 1000)
        if big <= CAP_MS and (not same or big <= max(FLOOR_MS, MAX_RATIO * small)):
            return ""
    return f"{small:.2f} ms at half the length, {big:.2f} ms in full"


def _sweep() -> None:
    from paraglide.safety import gate as g

    checks = {
        "deny": lambda t: g.DENY_TEXT.search(g.normalize_for_deny(t)),
        "windows": g.windows_deny,
        "windows_ask": g.windows_asks,
    }
    for prefix in DATA["prefixes"]:
        for unit in DATA["units"]:
            # Growing sizes, so an exponential search is named before it hangs.
            for size in (100, 400, DATA["cap"]):
                text, half = (prefix + unit * max(1, (n - len(prefix)) // len(unit)) for n in (size, size // 2))
                for name, check in checks.items():
                    print(f"case {name} {prefix!a} + {unit!a} to {size}", flush=True)
                    if slow := _slow(check, text, half):
                        sys.exit(slow)


def test_every_deny_pattern_is_fast_at_the_cap():
    try:
        done = subprocess.run([sys.executable, __file__], capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired as exc:
        last = (exc.stdout or b"").decode(errors="replace").splitlines()[-1:]
        raise AssertionError(f"never finished: {last}") from None
    assert done.returncode == 0, (done.stdout.splitlines()[-1:], done.stderr[-2000:])


if __name__ == "__main__":
    _sweep()
