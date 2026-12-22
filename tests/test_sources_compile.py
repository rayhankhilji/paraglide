"""Every Python source file compiles.

`git diff --check` does not catch what a bad merge can leave in a module, such
as a bare branch name, and the module then fails to import with
IndentationError. This test names the file and line of anything like that,
conflict markers included, before the tests that import the module fail with
less to go on.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIRS = ("src", "scripts", "clients/scripts")


def sources():
    for d in DIRS:
        base = ROOT / d
        if base.is_dir():
            yield from sorted(p for p in base.rglob("*.py") if "__pycache__" not in p.parts)


def test_every_source_file_compiles():
    failures = []
    for path in sources():
        try:
            compile(path.read_text(encoding="utf-8"), str(path), "exec")
        except SyntaxError as exc:  # IndentationError and TabError included
            failures.append(f"{path.relative_to(ROOT)}:{exc.lineno}: {exc.msg}")
    assert not failures, "\n".join(failures)


def test_a_stray_branch_label_is_caught():
    # What a bad merge can leave inside a method body.
    broken = (
        "class Hub:\n    def __init__(self):\n        self.a = 1\n fix-issue-974-shutdown-delay\n        self.b = 2\n"
    )
    try:
        compile(broken, "server.py", "exec")
    except SyntaxError as exc:
        assert exc.lineno == 4
    else:
        raise AssertionError("a bare branch label compiled")


def test_sources_are_found():
    assert any(p.name == "__init__.py" and p.parent.name == "server" for p in sources())
