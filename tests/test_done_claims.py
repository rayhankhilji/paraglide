"""What the done check is asked, and when a refused done ends the task."""

import asyncio

from paraglide.brain.loop import MAX_CLAIMS, MAX_REFUSED
from test_brain import _live, _screen_moves_after_each_action


def test_done_said_again_without_doing_anything_ends_the_task():
    brain, provider, _, _ = _live('done "the video plays"\n', max_turns=40)
    result = asyncio.run(brain.run("play a video"))
    assert result.status == "unverified" and result.summary == "the video plays"
    assert "again and again" in result.error and len(provider.calls) == 2


def test_a_screen_that_keeps_moving_does_not_keep_the_task_going():
    """A playing video changes the screen all the time."""
    brain, provider, _, _ = _live('done "the video plays"\n', max_turns=40)
    verify = brain._verify_done

    async def moving(summary):
        brain.ring.changes += 1
        return await verify(summary)

    brain._verify_done = moving
    result = asyncio.run(brain.run("play a video"))
    assert result.status == "unverified" and len(provider.calls) == MAX_CLAIMS


def test_done_after_more_work_is_checked_again_but_not_for_ever():
    brain, provider, _, _ = _live([f'type "{n}"\ndone "typed"\n' for n in range(9)], max_turns=9)
    _screen_moves_after_each_action(brain)
    result = asyncio.run(brain.run("fill the form"))
    assert result.status == "unverified" and result.turns == MAX_REFUSED


def test_the_done_check_goes_by_what_the_user_wants_by_now():
    brain, _, _, _ = _live('done "ok"\n')
    assert brain._expected == "everything the task asks for is complete."
    brain.dialogue = [("you", "Which file?"), ("user", "play a video")]
    assert "something else instead" in brain._expected
