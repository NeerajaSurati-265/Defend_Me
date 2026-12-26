"""Follow-up questions at the High level. They belong to their question, so an interview still has 10 results."""

import json

from ..db import Database
from ..llm.tokens import shorten
from ..repo.mask import mask
from .repeats import same_text
from .verify import usable_text

MAX_FOLLOW_UPS = 2
ANSWER_TOKENS = 1_300  # about 5,000 characters of English
FOLLOW_UP_TOKENS = 500


def attach(db: Database, rows: list[dict]) -> list[dict]:
    """Add `follow_ups` to rows that have a question `id`. The caller has checked the owner."""
    ids = [row["id"] for row in rows]
    found = db.all(
        """SELECT id, question_id, text, answer_text, input_mode FROM follow_ups
           WHERE question_id IN (SELECT value FROM json_each(?)) ORDER BY question_id, position""",
        json.dumps(ids),
    )
    return [
        row | {"follow_ups": [
            {k: f[k] for k in ("id", "text", "answer_text", "input_mode")} for f in found if f["question_id"] == row["id"]
        ]}
        for row in rows
    ]  # fmt: skip


def said(first_answer: str, follow_ups: list[dict]) -> str:
    """Everything the student said for one question."""
    return "\n\n".join([first_answer, *(f["answer_text"] for f in follow_ups if f["answer_text"])])


def conversation(first_answer: str, follow_ups: list[dict]) -> str:
    """What the AI sees: secrets hidden, and very long answers cut so that the request always fits."""
    parts = [shorten(mask(first_answer), ANSWER_TOKENS)]
    for f in follow_ups:
        if f["answer_text"]:
            parts.append(f"Interviewer: {f['text']}\nStudent: {shorten(mask(f['answer_text']), FOLLOW_UP_TOKENS)}")
    return "\n\n".join(parts)


def usable_follow_up(text: str, question: str, follow_ups: list[dict]) -> bool:
    """A real question that was not just asked."""
    earlier = [question, *(f["text"] for f in follow_ups)]
    return usable_text(text) and not any(same_text(text, old) for old in earlier)
