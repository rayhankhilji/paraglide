"""`fake` replays a script from PARAGLIDE_FAKE_SCRIPT_FILE for offline benches.

A wrong path or a non-UTF-8 file must not escape as a raw OSError or
UnicodeDecodeError traceback from inside provider construction: the operator
sets the variable, so the error names it.
"""

import pytest

from paraglide.providers.fake import create


def test_missing_script_file_names_the_variable(tmp_path, monkeypatch):
    monkeypatch.setenv("PARAGLIDE_FAKE_SCRIPT_FILE", str(tmp_path / "missing.txt"))
    with pytest.raises(ValueError, match="PARAGLIDE_FAKE_SCRIPT_FILE"):
        create("bench", None)


def test_non_utf8_script_file_names_the_variable(tmp_path, monkeypatch):
    path = tmp_path / "script.txt"
    path.write_bytes(b"\xff\xfe not utf-8 \x80")
    monkeypatch.setenv("PARAGLIDE_FAKE_SCRIPT_FILE", str(path))
    with pytest.raises(ValueError, match="PARAGLIDE_FAKE_SCRIPT_FILE"):
        create("bench", None)


def test_script_file_still_replays(tmp_path, monkeypatch):
    path = tmp_path / "script.txt"
    path.write_text('say "one"\n---\nsay "two"\n', encoding="utf-8")
    monkeypatch.setenv("PARAGLIDE_FAKE_SCRIPT_FILE", str(path))
    assert create("bench", None).scripts == ['say "one"\n', 'say "two"\n']
