"""The small interface every AI provider implements."""

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class LLMRequest:
    purpose: str  # e.g. "judge"; used for logs and by the fake provider
    system: str  # our own instructions
    data: dict[str, str]  # untrusted text, sent in clearly marked blocks
    schema: dict[str, Any]  # JSON schema the reply must match
    max_output_tokens: int
    shrinkable: tuple[str, ...] = ()  # data blocks that may lose lines from the end to fit
    facts: dict[str, Any] = field(default_factory=dict)  # structured copy of data, for the fake only


@dataclass(frozen=True)
class LLMReply:
    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0


class LLMError(Exception):
    """The provider failed in a way the user should hear about. The message is safe to show."""


class LLMProvider(Protocol):
    name: str

    def complete(self, request: LLMRequest, user_message: str) -> LLMReply: ...
