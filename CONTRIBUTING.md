# Contributing to Paraglide

Python brain `src/paraglide/` <-> `protocol/paraglide-protocol.v1.json` over loopback WebSocket <-> clients: `app/` (Swift, macOS), `clients/` (Rust, Windows and Linux).

- A request: `server/session.py` `start()` -> `instant.match` (fixed phrases) -> `ground.lines` (one named element) -> `brain/loop.py` (planner). Every command then passes `safety/gate.py`.
- Check: `make venv` once, `.venv/bin/python -m pytest tests/test_<area>.py`, `make fmt`; `make ci` is the merge gate. Failures name the rule and the file to change (`tests/test_repo_rules.py`, `scripts/ci/gate.py`).
- `safety/gate.py`: `tests/fixtures/safety/gate_golden.json` pins its verdicts. Never edit a verdict to make a test pass; a looser one is the maintainer's call.
- Protocol: change the schema first, with an example; then the brain, `Protocol.swift` and `clients/protocol/src/lib.rs`. A new optional field stays v1. Removing, renaming or redefining one needs v2 at a new path.
- New provider: `create(model, config)` in `providers/<vendor>.py`, then `VENDORS`, `DEFAULT_KEY_ENVS`, `DEFAULT_BASE_URLS`, a mocked streaming test. Never put a key in an error.
- `app/` builds only on macOS. If you edited Swift elsewhere, say it was not compiled.
