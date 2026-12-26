"""Plain-code check that a question was not already answered."""

import re

from .question import Question

_SMALL_WORDS = set(
    "a an and are as at be by can did do does for from how i if in is it its of on or that the then there this to "
    "was were what when where which who why will with would you your here have has had should could project code "
    "file function explain describe tell me".split()
)


def words(text: str) -> frozenset[str]:
    """The words that carry meaning. Names such as top_k stay whole."""
    found = re.findall(r"[a-z0-9_]+(?:[./-][a-z0-9_]+)*", text.lower())
    return frozenset(w for w in found if w not in _SMALL_WORDS)


def similarity(a: str, b: str) -> float:
    left, right = words(a), words(b)
    if not left or not right:
        return float(a.strip().lower() == b.strip().lower())
    return len(left & right) / len(left | right)


def same_text(a: str, b: str) -> bool:
    names_a, names_b = (set(re.findall(r"`([^`]+)`", text.lower())) for text in (a, b))
    if names_a and names_b and names_a != names_b:
        return False  # the same question about different code is a different question
    return similarity(a, b) >= SAME_TEXT


SAME_TEXT = 0.7
SAME_TOPIC = 0.6


def same_place(a: dict | None, b: dict | None) -> bool:
    if not a or not b or a.get("path") is None or a.get("path") != b.get("path"):
        return False
    return a["start"] <= b["end"] and b["start"] <= a["end"]


class RepeatChecker:
    """Knows every answered question of a project, plus those already chosen for this interview."""

    def __init__(self, asked: list[dict]):
        self._asked = [(row["text"], row["topic"], row["source_ref"]) for row in asked]

    def is_repeat(self, question: Question) -> bool:
        return any(
            same_text(question.text, text)
            or (same_place(question.source_ref, source) and similarity(question.topic, topic) >= SAME_TOPIC)
            for text, topic, source in self._asked
        )

    def add(self, question: Question) -> None:
        self._asked.append((question.text, question.topic, question.source_ref))

    def times_asked(self, path: str, start: int, end: int) -> int:
        place = {"path": path, "start": start, "end": end}
        return sum(same_place(place, source) for _, _, source in self._asked)

    def times_docs_used(self, url: str) -> int:
        return sum(bool(source) and source.get("docs", {}).get("url") == url for _, _, source in self._asked)

    def short_list(self, limit: int = 25) -> list[str]:
        """The newest questions, shortened, for the model to avoid."""
        return [text[:110] for text, _, _ in self._asked[-limit:]]
