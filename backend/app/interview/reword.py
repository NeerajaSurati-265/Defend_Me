"""Bring back open gaps as new questions with different words."""

from pydantic import BaseModel

from ..llm.base import LLMRequest
from .generate import MAX_WAIT, QuestionMaker
from .levels import LEVEL_STYLE, LEVELS, ROLES
from .question import Question
from .repeats import similarity
from .verify import names_exist, usable_text

MAX_GAPS = 3


class Reworded(BaseModel):
    gap_number: int
    text: str


class RewordedGaps(BaseModel):
    questions: list[Reworded]


PROMPT = """
A student could not answer some interview questions about their project. Ask about each gap again with one new \
question. Role: {role}. Level {level}: {style}
- Test the same idea and the same code, but use clearly different words and a different angle.
- One or two short sentences in plain English. Do not give away the answer or mention that they missed it before.
- gap_number is the number of the gap. Write exactly one question for each gap."""

_PLAIN = [
    "Let's go back to {topic}. Explain it to me as if I just joined your team.",
    "What is the main idea behind {topic} here, and what would go wrong without it?",
    "Suppose I disagree with how you handled {topic}. How would you defend it?",
    "If you had to teach {topic} in one minute, what would you say first?",
]


def gap_questions(maker: QuestionMaker, gaps: list[dict], wordings: dict[int, list[str]], role: str, level: str) -> list[Question]:
    """`gaps` come most urgent first. Gaps whose code was deleted are left for later."""
    due = []
    for gap in gaps:
        found, source = relocate(maker, gap["source"])
        if found:
            due.append((gap, source))
        if len(due) == MAX_GAPS:
            break
    if not due:
        return []

    text = "\n\n".join(
        f"GAP {i}. Topic: {gap['topic']}\nAsked before: {' / '.join(wordings[gap['id']][-3:])}\n"
        f"Points: {'; '.join(gap['expected_points'])}"
        + (f"\nCode from {source['path']}:\n" + "\n".join(source["snippet"].split("\n")[:20]) if source else "")
        for i, (gap, source) in enumerate(due, start=1)
    )
    reply = maker.llm.ask(
        LLMRequest(
            purpose="reword",
            system=PROMPT.format(role=ROLES[role], level=LEVELS[level], style=LEVEL_STYLE[level]),
            data={"gaps": text},
            reply=RewordedGaps,
            max_output_tokens=1_200,
            shrinkable=("gaps",),
            facts={"gaps": [gap for gap, _ in due], "wordings": wordings},
        ),
        RewordedGaps,
        maker.session_id,
        MAX_WAIT,
    )
    by_number = {item.gap_number: item.text.strip() for item in reply.questions}
    questions = []
    for i, (gap, source) in enumerate(due, start=1):
        earlier = wordings[gap["id"]]
        wording = by_number.get(i, "")
        if not (usable_text(wording) and names_exist(wording, maker.files) and is_new_wording(wording, earlier)):
            wording = plain_wording(gap["topic"], earlier)
        questions.append(
            Question("gap", wording, gap["area"], gap["topic"], gap["expected_points"], source, gap_id=gap["id"])
        )
    return questions


def is_new_wording(text: str, earlier: list[str]) -> bool:
    return all(similarity(text, old) < 0.85 for old in earlier)


def plain_wording(topic: str, earlier: list[str]) -> str:
    options = [option.format(topic=topic) for option in _PLAIN]
    return next((option for option in options if option not in earlier), options[len(earlier) % len(options)])


def relocate(maker: QuestionMaker, source: dict | None) -> tuple[bool, dict | None]:
    found, moved = _find_code(maker, source)
    if moved and source and "docs" in source:  # a docs question keeps its docs page
        moved |= {"type": "docs", "docs": source["docs"]}
    return found, moved


def _find_code(maker: QuestionMaker, source: dict | None) -> tuple[bool, dict | None]:
    """Find a gap's code in the newest commit, because lines move. (False, None) if it is gone."""
    if source is None:
        return True, None
    content = maker.files.get(source["path"])
    if content is None:
        return False, None
    lines, old = content.split("\n"), source["snippet"].split("\n")
    for start in range(len(lines)):
        if lines[start : start + len(old)] == old:
            return True, maker.source(source["path"], start + 1, start + len(old))
    first = next(line for line in old if line.strip())
    if first in lines:  # edited since, but it still begins the same way
        start = lines.index(first) + 1
        return True, maker.source(source["path"], start, min(start + len(old) - 1, len(content.rstrip("\n").split("\n"))))
    return False, None
