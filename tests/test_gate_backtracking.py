"""Deny checks answer fast on adversarial input, whatever a model writes.

Every prefix with every unit in fixtures/safety/backtracking.json is repeated to
the 2,000-character `type` cap. The bound at the cap is the property that
matters: quadratic or exponential backtracking cannot stay under it. A child
process runs the sweep because Python cannot interrupt a running regex.
"""

import json
import subprocess
import sys
import time
from pathlib import Path

DATA = json.loads((Path(__file__).parent / "fixtures/safety/backtracking.json").read_text(encoding="utf-8"))
CAP_MS = 10.0  # linear searches take about 2.5 ms
TRIES = 30  # best of: a busy machine makes single timings noisy


def _sweep() -> None:
    from freefall.safety import gate as g

    checks = {
        "deny": lambda t: g.DENY_TEXT.search(g.normalize_for_deny(t)),
        "windows": g.windows_deny,
        "windows_ask": g.windows_asks,
    }
    for prefix in DATA["prefixes"]:
        for unit in DATA["units"]:
            # Growing sizes, so an exponential search is named before it hangs.
            for size in (100, 400, DATA["cap"]):
                text = prefix + unit * max(1, (size - len(prefix)) // len(unit))
                for name, check in checks.items():
                    print(f"case {name} {prefix!a} + {unit!a} to {size}", flush=True)
                    for _ in range(TRIES):
                        start = time.process_time()
                        check(text)
                        if (time.process_time() - start) * 1000 <= CAP_MS:
                            break
                    else:
                        sys.exit(f"over {CAP_MS} ms")


def test_every_deny_pattern_is_fast_at_the_cap():
    try:
        done = subprocess.run([sys.executable, __file__], capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired as exc:
        last = (exc.stdout or b"").decode(errors="replace").splitlines()[-1:]
        raise AssertionError(f"never finished: {last}") from None
    assert done.returncode == 0, (done.stdout.splitlines()[-1:], done.stderr[-2000:])


if __name__ == "__main__":
    _sweep()
