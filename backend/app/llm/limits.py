"""Keep requests inside the provider's limits, using a log of what was already sent."""

import time
from collections.abc import Callable

from ..config import Limits
from ..db import Database
from .base import LimitReached, LLMError

MINUTE, DAY = 60, 86_400


class RateLimiter:
    def __init__(self, db: Database, limits: Limits, clock: Callable[[], float] = time.time):
        self.db = db
        self.limits = limits
        self.clock = clock
        self._paused_until = 0.0  # set when the provider itself says "wait"

    def reserve(self, tokens: int, purpose: str, session_id: int | None, model: str) -> int:
        """Book a request before sending it. Raises LimitReached if it has to wait."""
        limits = self.limits
        for allowed in (limits.tokens_per_minute, limits.tokens_per_day):
            if allowed and tokens > allowed:
                raise LLMError(f"This request needs {tokens} tokens, but the limit is {allowed}.")
        with self.db.transaction() as c:  # reading and booking together, so two requests can't both fit
            now = self.clock()
            rows = c.all(
                "SELECT sent_at, tokens FROM llm_usage WHERE sent_at > ? ORDER BY sent_at", now - DAY
            )
            minute = [row for row in rows if row["sent_at"] > now - MINUTE]
            retry_at = max(
                self._paused_until,
                _free_at(minute, MINUTE, limits.requests_per_minute, limits.tokens_per_minute, tokens),
                _free_at(rows, DAY, limits.requests_per_day, limits.tokens_per_day, tokens),
            )
            if retry_at > now:
                raise LimitReached(retry_at)
            return c.insert(
                "llm_usage", session_id=session_id, purpose=purpose, model=model, sent_at=now,
                tokens=tokens, prompt_tokens=0, completion_tokens=0, status="sent",
            )  # fmt: skip

    def settle(self, usage_id: int, prompt_tokens: int, completion_tokens: int) -> None:
        """Replace the booked amount with what the provider really counted."""
        total = prompt_tokens + completion_tokens
        self.db.run(
            """UPDATE llm_usage SET status = 'done', prompt_tokens = ?, completion_tokens = ?,
               tokens = CASE WHEN ? > 0 THEN ? ELSE tokens END WHERE id = ?""",
            prompt_tokens, completion_tokens, total, total, usage_id,
        )  # fmt: skip

    def fail(self, usage_id: int) -> None:
        self.db.run("UPDATE llm_usage SET status = 'failed', tokens = 0 WHERE id = ?", usage_id)

    def pause(self, seconds: float) -> None:
        self._paused_until = max(self._paused_until, self.clock() + seconds)


def _free_at(rows: list[dict], window: int, max_requests: int, max_tokens: int, needed: int) -> float:
    """When enough old requests have left the window. 0 means "now"."""
    free_at = 0.0
    if max_requests and len(rows) >= max_requests:
        free_at = rows[len(rows) - max_requests]["sent_at"] + window
    if max_tokens:
        over = sum(row["tokens"] for row in rows) + needed - max_tokens
        for row in rows:
            if over <= 0:
                break
            over -= row["tokens"]
            free_at = max(free_at, row["sent_at"] + window)
    return free_at
