"""OpenRouter: one key, most models. Any model id OpenRouter lists works,
e.g. openrouter:google/gemini-3.1-flash-lite or openrouter:qwen/qwen2.5-vl-72b-instruct.

`model@Host` asks for that host first (`openrouter:qwen/qwen3.8-27b@Cerebras`): the
same model answers ten times faster on one than on another. When it is down or
full OpenRouter goes on to the next. `model~low` (after the host, if there is one) lets it
think before it answers: low, medium or high.

Reasoning is off by default for latency. Some models cannot turn it off
(OpenRouter lists them with `reasoning.mandatory`: gemini-3.5-flash-lite,
gemini-3.8-flash and the Gemini 4 models, among others) and answer HTTP 400
"Reasoning is mandatory". Then the request is sent once more with the lowest
effort they all accept (`low`), its text excluded, and `max_tokens` raised by
REASONING_HEADROOM: reasoning tokens count against `max_tokens`, so without it
a 600-token turn can spend everything thinking and return no command. The
provider remembers it for later turns.
"""

from __future__ import annotations

import re
from typing import AsyncIterator, Sequence

from .base import Frame, Message, ProviderError, ToolSpec
from .openai_compatible import OpenAICompatibleProvider

# Reasoning tokens a mandatory-reasoning model may spend at effort "low" on
# top of the turn's own max_tokens. Billed only when used.
REASONING_HEADROOM = 2048
MANDATORY_REASONING = {"effort": "low", "exclude": True}
# These always think. Asking them not to costs every task a refused request.
_THINKS = re.compile(r"anthropic/claude-(?:opus-5\.[56]|sonnet-5\.[56]|fable-5(?:\.\d)?)$")


def reasoning_mandatory(exc: ProviderError) -> bool:
    """OpenRouter refused `reasoning: {enabled: false}` for this model."""
    text = str(exc)
    return text.startswith("HTTP 400 from ") and "reasoning is mandatory" in text.lower()


class OpenRouterProvider(OpenAICompatibleProvider):
    vendor = "openrouter"
    # Set after OpenRouter said reasoning cannot be disabled for this model.
    reasoning_required = False

    def __init__(self, model: str, *args, **kwargs):
        model, _, self.effort = model.partition("~")
        model, _, self.host = model.partition("@")
        super().__init__(model, *args, **kwargs)
        self.reasoning_required = bool(_THINKS.match(model))

    def headers(self) -> dict[str, str]:
        if not self._key:
            raise ProviderError("no OpenRouter API key (set OPENROUTER_API_KEY)")
        h = super().headers()
        h["x-title"] = "Paraglide"
        return h

    def payload(self, messages: list[Message], images: Sequence[Frame], max_tokens: int) -> dict:
        if self.reasoning_required or self.effort:
            p = super().payload(messages, images, max_tokens + REASONING_HEADROOM)
            p["reasoning"] = {**MANDATORY_REASONING, **({"effort": self.effort} if self.effort else {})}
        else:
            p = super().payload(messages, images, max_tokens)
            # Keep latency low: no reasoning tokens unless the model requires them.
            p["reasoning"] = {"enabled": False}
        p["usage"] = {"include": True}
        if self.host:
            p["provider"] = {"order": [self.host]}
        if self.model.startswith("anthropic/"):
            del p["temperature"]  # the newer ones refuse it
            for m in p["messages"]:
                if m["role"] == "system":
                    # The same instructions go out every turn: cached, they are read, not reprocessed.
                    m["content"] = [{"type": "text", "text": m["content"], "cache_control": {"type": "ephemeral"}}]
        return p

    async def stream(
        self,
        messages: list[Message],
        *,
        images: Sequence[Frame] = (),
        tools: Sequence[ToolSpec] = (),
        max_tokens: int = 800,
    ) -> AsyncIterator[str]:
        try:
            async for text in super().stream(messages, images=images, tools=tools, max_tokens=max_tokens):
                yield text
            return
        except ProviderError as exc:
            # An HTTP 400 comes before any text, so nothing was yielded yet.
            if self.reasoning_required or not reasoning_mandatory(exc):
                raise
        self.reasoning_required = True
        async for text in super().stream(messages, images=images, tools=tools, max_tokens=max_tokens):
            yield text


def create(model: str, config) -> OpenRouterProvider:
    return OpenRouterProvider(model, config.api_key("openrouter"), config.base_url("openrouter"))
