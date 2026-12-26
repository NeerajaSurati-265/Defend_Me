"""The English and clarity check. It is kept apart from the technical verdict."""

import re

from pydantic import BaseModel

MIN_WORDS = 8  # shorter answers say too little about how someone communicates


class Fix(BaseModel):
    original: str
    better: str
    why: str


class Clarity(BaseModel):
    starts_with_point: bool
    easy_to_follow: bool
    fixes: list[Fix]
    clearer_version: str


PROMPT = """
- clarity: judge only how the answer is said, never the technical content.
  - starts_with_point: true if the first sentence answers the question.
  - easy_to_follow: true if sentences are short and in a sensible order.
  - fixes: at most 2 grammar or wording problems that change or hide the meaning. original must be copied \
exactly from the answer. Use an empty list if there are none.
  - clearer_version: the student's own answer in simple English, with the same ideas and no new facts.
  - {mode}Never comment on accent, and never count filler words."""

_VOICE = (
    "This answer came from speech recognition. Ignore punctuation, capital letters and words that look misheard. "
)


def clarity_prompt(input_mode: str) -> str:
    return PROMPT.format(mode=_VOICE if input_mode == "voice" else "")


def _plain(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.lower()))


def check_clarity(clarity: Clarity, answer: str, keep_known_numbers) -> dict | None:
    """Keep only fixes that quote the answer. Returns None when the answer is too short to judge."""
    if len(answer.split()) < MIN_WORDS:
        return None
    fixes = [
        {"original": fix.original.strip(), "better": fix.better.strip(), "why": fix.why.strip()}
        for fix in clarity.fixes
        if _plain(fix.original) and _plain(fix.better) != _plain(fix.original)
        and f" {_plain(fix.original)} " in f" {_plain(answer)} "
    ]  # fmt: skip
    return {
        "starts_with_point": clarity.starts_with_point,
        "easy_to_follow": clarity.easy_to_follow,
        "fixes": fixes[:2],
        "clearer_version": keep_known_numbers(clarity.clearer_version, answer, 8),
    }


def communication_verdict(clarity: dict | None) -> str | None:
    """Both checks passed: Clear. One: Partly clear. None: Gap."""
    if clarity is None:
        return None
    passed = clarity["starts_with_point"] + clarity["easy_to_follow"]
    return ["Gap", "Partly clear", "Clear"][passed]
