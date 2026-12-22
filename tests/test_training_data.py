"""What goes into training: valid replies only, and nothing that is kept back for testing."""

import gzip
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "training"))
import build  # noqa: E402
import train  # noqa: E402


def rows(name):
    with gzip.open(os.path.join(HERE, "training", "data", name + ".jsonl.gz"), "rt") as f:
        return [json.loads(line) for line in f]


def test_every_example_is_valid_and_of_an_open_family():
    for r in rows("train") + rows("dev"):
        assert not build.locked(r["family"])
        assert r["messages"][0]["role"] == "system" and r["messages"][-1]["role"] == "assistant"
        assert build.valid(r["messages"][-1]["content"])


def test_nothing_is_in_both():
    key = lambda r: json.dumps(r["messages"][1:])  # noqa: E731
    assert not {key(r) for r in rows("train")} & {key(r) for r in rows("dev")}


def test_a_broken_reply_is_left_out():
    assert build.valid('say "Done."')
    assert not build.valid('event {"title":"Lunch"')
    assert not build.valid("I think I should move it")


def test_without_go_it_only_prints_the_price(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["train.py"])
    train.main()
    assert "about $" in capsys.readouterr().out
