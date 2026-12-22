"""`tell "App" to ...` and `play "..." in "Spotify"`: the app does it and says so."""

import asyncio
import json
from pathlib import Path

import pytest

from paraglide import scripting, spotify
from paraglide.brain.loop import Brain
from paraglide.brain.prompt import system_prompt
from paraglide.commands import Command, Rejected, parse_line
from paraglide.decide.base import Answer
from paraglide.safety.gate import SafetyGate
from brain_host import as_brain_host
from test_head_start import session
from test_held_back_lines import begin, by_turn
from test_late_lines import CAPS, el
from test_server import send

LINES = json.loads((Path(__file__).parent / "fixtures" / "tell_lines.json").read_text("utf-8"))
MAC = {**CAPS, "platform": "macos", "capabilities": [*CAPS["capabilities"], "tell"]}


@pytest.mark.parametrize("line", LINES["runs"])
def test_runs(line):
    cmd = parse_line(line)
    assert isinstance(cmd, Command) and cmd.verb == "tell", cmd
    assert parse_line(cmd.raw) == Command("tell", cmd.args, cmd.raw)  # what goes to the client reads the same


@pytest.mark.parametrize("line", LINES["refused"])
def test_refused(line):
    assert isinstance(parse_line(line), Rejected)


def test_prose_is_no_line():
    assert parse_line("Tell the user it is done") is None


def test_play_names_where():
    assert parse_line('play "lofi" in "Spotify"').args == {"text": "lofi", "app": "Spotify"}
    assert parse_line('play "lofi"').args == {"text": "lofi"}
    assert parse_line('play "lofi" on YouTube').args == {"text": "lofi"}
    assert isinstance(parse_line('play "lofi" in "Winamp"'), Rejected)


@pytest.mark.parametrize(
    "line, confirmations, action",
    [
        ('tell "Spotify" to pause', True, "allow"),
        ('tell "Notes" to make new note with properties {name:"delete me"}', True, "allow"),
        ('tell "Messages" to send "hi" to buddy "Sam"', True, "confirm"),
        ('tell "Messages" to send "hi" to buddy "Sam"', False, "allow"),
        ('tell "Notes" to delete note 1', True, "confirm"),
        ('tell "Notes" to quit', False, "confirm"),
    ],
)
def test_the_gate(monkeypatch, line, confirmations, action):
    as_brain_host(monkeypatch, "macos")
    gate = SafetyGate(confirmations=confirmations, platform="macos")
    assert asyncio.run(gate.check(parse_line(line))).action == action


def test_the_gate_checks_a_command_built_elsewhere(monkeypatch):
    as_brain_host(monkeypatch, "macos")
    cmd = Command("tell", {"app": "Notes", "do": 'do shell script "id"'}, "x")
    assert asyncio.run(SafetyGate(platform="macos").check(cmd)).action == "deny"


def test_the_prompt_offers_it_only_to_a_client_that_can():
    assert "tell" in system_prompt(platform="macos", app_client=True, tells=True)
    assert 'tell "' not in system_prompt(platform="macos", app_client=True)
    for line in system_prompt(platform="macos", app_client=True, tells=True).splitlines():
        if line.startswith('tell "') and "STATEMENT" not in line:
            assert isinstance(parse_line(line), Command), line


def test_started():
    a, b = "playing | t:1 | Adele | Hello", "playing | t:2 | Weird Al Yankovic | Eat It"
    assert spotify.started(b, a, "weird al eat it") and spotify.started(a, None, "x")
    assert spotify.started(a, a, "Hello Adele") and not spotify.started(a, a, "Eat It Weird Al")
    assert not spotify.started("paused | t:1 | Adele | Hello", None, "Hello") and not spotify.started(None, None, "x")
    assert spotify.started("playing | t:3 | A | B | C", None, "x") and '"B | C" by A' == spotify.describe(
        "playing | t:3 | A | B | C"
    )
    assert scripting.problem("Spotify", spotify.NOW) is None


class Mac:
    """Answers command lines the way the Mac client does. Spotify plays once `key` is pressed."""

    def __init__(self, ws, key="shift+return", tell=None):
        self.ws, self.key, self.tell, self.lines = ws, key, tell, []
        self.now = "paused | t:1 | Adele | Hello"

    async def run(self, until_asked, asked):
        """Until the planner was asked that often, or the task ended."""
        async with asyncio.timeout(12):
            while len(asked) < until_asked:
                try:
                    event = json.loads(await asyncio.wait_for(self.ws.recv(), 0.05))
                except TimeoutError:
                    continue
                if event["type"] == "computer.commands":
                    await self.does(event["data"]["cmds"][0])

    async def does(self, cmd):
        line = cmd["line"]
        self.lines.append(line)
        result = dict(cmd_id=cmd["cmd_id"], at=1, ok=True, observed={"via": "pid-events"})
        if line == f"press {self.key}":
            self.now = "playing | t:2 | Weird Al Yankovic | Eat It"
        if line.startswith("tell"):
            result |= self.tell or {"observed": {"via": "script", "answer": self.now}}
        await send(self.ws, "computer.command.results", results=[result])


SEARCH = ['open "Spotify"', "press cmd+k", "press cmd+a", 'type "eat it"']


@pytest.fixture
def quick(monkeypatch):
    monkeypatch.setattr(spotify, "TRIES", [("shift+return", 0.01), ("return", 0.01)])
    monkeypatch.setattr(spotify, "STARTS_WITHIN_S", 0.3)


def plays(monkeypatch, tell=None, key="shift+return", create=MAC):
    async def run():
        plan = by_turn(t1=['play "eat it" in "Spotify"'], t2=["wait 1"])
        async with session(monkeypatch, plan, create) as (ws, s, asked):
            s.confirmations = False
            await begin(ws, el(1, "Play"))
            mac = Mac(ws, key, tell)
            await mac.run(2, asked)
            return mac.lines, asked[1]

    return asyncio.run(run())


def test_play_in_spotify_is_keys_and_its_own_word(monkeypatch, quick):
    lines, said = plays(monkeypatch)
    assert [x for x in lines if not x.startswith("tell")] == [*SEARCH, "press shift+return"]
    assert '"Eat It" by Weird Al Yankovic' in said


def test_the_other_key_when_the_first_starts_nothing(monkeypatch, quick):
    lines, said = plays(monkeypatch, key="return")
    assert [x for x in lines if not x.startswith("tell")] == [
        *SEARCH,
        "press shift+return",
        "press escape",
        *SEARCH[1:],
        "press return",
    ]
    assert '"Eat It" by Weird Al Yankovic' in said


def test_nothing_plays(monkeypatch, quick):
    lines, said = plays(monkeypatch, key="nothing")
    assert "not playing it" in said and "press return" in lines


def test_no_second_key_when_spotify_cannot_be_asked(monkeypatch, quick):
    lines, said = plays(monkeypatch, tell={"ok": False, "error": "script_denied"})
    assert "press return" not in lines and "could not be asked" in said
    lines, said = plays(monkeypatch, create={**CAPS, "platform": "macos"})  # an older client
    assert lines == [*SEARCH, "press shift+return"] and "could not be asked" in said


def tells(monkeypatch, tell, *plan):
    async def run():
        async with session(monkeypatch, by_turn(t1=list(plan), t2=["wait 1"]), MAC) as (ws, s, asked):
            s.confirmations = False
            await begin(ws, el(1, "Play"))
            mac = Mac(ws, tell=tell)
            await mac.run(2, asked)
            return mac.lines, asked[1]

    return asyncio.run(run())


def test_the_answer_comes_back(monkeypatch):
    said = {"observed": {"via": "script", "answer": "Milk\nEggs"}}
    lines, asked = tells(monkeypatch, said, 'tell "Notes" to get name of note 1')
    assert lines == ['tell "Notes" to get name of note 1'] and "Milk Eggs" in asked


def test_a_refusal_goes_back_to_the_planner(monkeypatch):
    error = {"ok": False, "error": "script_failed: Notes got an error: no note"}
    lines, asked = tells(monkeypatch, error, 'tell "Notes" to get note 9', "press return")
    assert len(lines) == 1 and "no note" in asked and "another way" in asked


def test_done_after_an_answer_is_judged_with_it(monkeypatch):
    seen = []

    async def run():
        async with session(monkeypatch, by_turn(t1=['tell "Spotify" to pause', 'done "paused"']), MAC) as (
            ws,
            s,
            asked,
        ):
            s.confirmations = False

            async def decide(self, questions, text="", images=()):
                seen.append((questions[0].instructions, text))
                return []

            monkeypatch.setattr(Brain, "_decide", decide)
            await begin(ws, el(1, "Play"))
            mac = Mac(ws)
            async with asyncio.timeout(5):
                while not seen:
                    try:
                        event = json.loads(await asyncio.wait_for(ws.recv(), 0.05))
                    except TimeoutError:
                        continue
                    if event["type"] == "computer.commands":
                        await mac.does(event["data"]["cmds"][0])

    asyncio.run(run())
    assert "apps' own answers" in seen[0][0] and "Spotify, told to pause" in seen[0][1]


def test_what_worked_goes_first_and_names_are_names(monkeypatch):
    monkeypatch.setattr(spotify, "TRIES", list(spotify.TRIES))
    spotify.remember("return")
    assert [k for k, _ in spotify.TRIES] == ["return", "shift+return"]
    words = {"my workout playlist": "workout", "Chill playlist": "Chill", "My Way Sinatra": "My Way Sinatra"}
    assert {q: spotify.search_words(q) for q in words} == words


def test_the_user_hears_what_the_app_answered(monkeypatch):
    """The step is done, the question is not: no early end before it is said."""

    async def decide(self, questions, text="", images=()):
        assert not images
        return [Answer(name=q.name, kind=q.kind, probability=0.99) for q in questions]

    monkeypatch.setattr(Brain, "_decide", decide)
    said = {"observed": {"via": "script", "answer": "Hello"}}
    _, asked = tells(monkeypatch, said, 'tell "Spotify" to get name of current track')
    assert "Hello" in asked


def test_an_empty_answer_after_it_does_not_hide_it():
    brain = Brain.__new__(Brain)
    brain.feedback, brain._answers, brain._learned, brain._turn_no, brain._untold = [], [], [], 1, False
    brain._answered(parse_line('tell "Spotify" to get name of current track'), "Hello")
    brain._answered(parse_line('tell "Music" to get name of current track'), "")
    assert brain._untold
