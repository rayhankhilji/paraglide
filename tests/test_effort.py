"""`model@Host~low`: where it runs, and how long it may think."""

from paraglide.direct.lane import LATE_S, THINKS_LATE_S
from paraglide.providers.base import Message
from paraglide.providers.openrouter import OpenRouterProvider


def payload(model):
    p = OpenRouterProvider(model, "key", "https://openrouter.ai/api/v1")
    return p, p.payload([Message("user", "Hi")], (), 800)


def test_effort_and_host_are_read_from_the_name():
    p, sent = payload("qwen/qwen3.8-27b@Cerebras~low")
    assert (p.model, sent["provider"]) == ("qwen/qwen3.8-27b", {"order": ["Cerebras"]})
    assert sent["reasoning"] == {"effort": "low", "exclude": True} and sent["max_tokens"] > 800


def test_without_it_nothing_is_thought_through():
    _, sent = payload("qwen/qwen3.8-27b@Cerebras")
    assert sent["reasoning"] == {"enabled": False} and sent["max_tokens"] == 800


def test_one_that_always_thinks_gets_more_time_before_the_backup_is_asked():
    assert payload("anthropic/claude-sonnet-5.6@google-vertex~low")[0].reasoning_required
    assert THINKS_LATE_S > LATE_S
