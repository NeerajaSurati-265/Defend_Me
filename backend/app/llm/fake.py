"""A free, offline provider for development and tests. Its output is predictable, not smart."""

import json
from collections.abc import Callable

from .base import LLMError, LLMReply, LLMRequest, Prompt

Handler = Callable[[LLMRequest], dict]


class FakeProvider:
    name = "fake"
    schema_in_prompt = False

    def __init__(self) -> None:
        self.handlers: dict[str, Handler] = {}

    def complete(self, request: LLMRequest, prompt: Prompt) -> LLMReply:
        handler = self.handlers.get(request.purpose)
        if handler is None:
            raise LLMError(f"The fake AI has no answer for '{request.purpose}'.")
        return LLMReply(json.dumps(handler(request)))
