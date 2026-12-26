"""The small interface every AI provider implements, and the errors they can raise."""

from dataclasses import dataclass, field
from typing import Any, Protocol

from pydantic import BaseModel

from ..errors import UserError


@dataclass(frozen=True)
class LLMRequest:
    purpose: str  # e.g. "judge"; used for logs and by the fake provider
    system: str  # our own instructions
    data: dict[str, str]  # untrusted text, sent in clearly marked blocks
    reply: type[BaseModel]  # the shape the reply must have
    max_output_tokens: int  # includes the model's reasoning
    shrinkable: tuple[str, ...] = ()  # data blocks that may lose lines from the end to fit
    facts: dict[str, Any] = field(default_factory=dict)  # structured copy of data, for the fake only


@dataclass(frozen=True)
class Prompt:
    """What is really sent, after counting and shortening."""

    system: str
    user: str
    schema: dict[str, Any]
    max_output_tokens: int


@dataclass(frozen=True)
class LLMReply:
    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0


class LLMProvider(Protocol):
    name: str
    schema_in_prompt: bool  # True when the provider can't enforce a schema by itself

    def complete(self, request: LLMRequest, prompt: Prompt) -> LLMReply: ...


class LLMError(UserError):
    """The AI failed. The message is safe to show and never contains the key."""

    def __init__(self, message: str):
        super().__init__(message, 502)


class LimitReached(LLMError):
    """The free limit is used up until `retry_at` (seconds since 1970)."""

    def __init__(self, retry_at: float, message: str = "The AI limit is used up for now. Your work is saved."):
        super().__init__(message)
        self.retry_at = retry_at


class ProviderBusy(Exception):
    """The provider answered 429. Wait this many seconds."""

    def __init__(self, seconds: float):
        self.seconds = seconds


class ProviderDown(Exception):
    """A network problem or a 5xx answer. Worth one more try."""


class SchemaUnsupported(Exception):
    """The provider refused the strict schema. Try again with the schema in the prompt."""


class BadReply(Exception):
    """The reply is not the JSON we asked for."""
