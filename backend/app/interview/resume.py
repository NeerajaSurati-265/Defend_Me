"""Check resume lines against the code, and ask me to defend the ones that are there."""

import re

from pydantic import BaseModel

from ..llm.base import LLMRequest
from ..repo.map import classify
from ..repo.mask import mask
from .excerpts import Excerpt, cut
from .generate import MAX_WAIT, QuestionMaker
from .levels import LEVEL_STYLE, LEVELS, ROLES, Area
from .question import Question
from .repeats import RepeatChecker, words
from .verify import clean_points, names_exist, usable_text

MAX_BULLETS = 8
MAX_QUESTIONS = 2


class ResumeItem(BaseModel):
    bullet_number: int
    supported: bool
    path: str
    start_line: int
    end_line: int
    question: str
    area: Area
    topic: str
    expected_points: list[str]


class ResumeItems(BaseModel):
    items: list[ResumeItem]


PROMPT = """
Check resume lines about a project against its code. For each line, look only at the code shown for it.
- supported: true only if the code shown really does what the line says. Similar words are not enough. \
Numbers such as speed or accuracy need code or data that shows them.
- If supported: give the exact path and the first and last line numbers of the proof (at most 30 lines), and \
write one question that tests whether the student can defend this line. Role: {role}. Level {level}: {style}
- If not supported: use supported false, an empty path, 0 for both lines, and empty text fields and list.
- question: one or two short sentences in plain English that do not give away the answer. topic: 2 to 5 words. \
expected_points: 2 to 4 short facts from the code.
Give one item for every line."""


def parse_bullets(text: str) -> list[str]:
    """One resume line per row, without bullet signs."""
    rows = (re.sub(r"^[\s•●▪◦‣*–—-]+|^\s*\d+[.)]\s+", "", row).strip() for row in text.splitlines())
    return [row[:300] for row in rows if len(row) >= 10][:MAX_BULLETS]


def find_code(bullet: str, pieces: list[Excerpt]) -> Excerpt | None:
    """The piece of code that shares the most, and rarest, words with a resume line."""
    wanted = {w for word in words(bullet) for w in re.split(r"[./_-]", word) if len(w) > 2}
    texts = [f"{piece.path}\n{piece.text}".lower() for piece in pieces]
    best, best_score = None, 0.0
    counts = {w: sum(w in text for text in texts) for w in wanted}
    for piece, text in zip(pieces, texts, strict=True):
        score = sum(1 / counts[w] for w in wanted if w in text)
        if score > best_score:
            best, best_score = piece, score
    return best


def check_resume(
    maker: QuestionMaker, bullets: list[str], role: str, level: str, checker: RepeatChecker
) -> tuple[list[dict], list[Question]]:
    """Return one check per line, and up to 2 questions about lines the code supports."""
    pieces = [p for path, text in maker.files.items() if classify(path) != "docs" for p in cut(path, text)]
    found = {i: piece for i, bullet in enumerate(bullets) if (piece := find_code(bullet, pieces))}
    checks = [{"bullet": bullet, "status": "not_found", "source": None, "topic": None} for bullet in bullets]
    if not found:
        return checks, []

    # Each piece is sent once, even if several lines need it.
    unique = list(dict.fromkeys(found.values()))
    lines = "\n".join(
        f"{i + 1}. {mask(bullets[i])} (code: {piece.path}, from line {piece.start})" for i, piece in found.items()
    )
    reply = maker.llm.ask(
        LLMRequest(
            purpose="resume",
            system=PROMPT.format(role=ROLES[role], level=LEVELS[level], style=LEVEL_STYLE[level]),
            data={"resume_lines": lines, "code": "\n\n".join(piece.numbered for piece in unique)},
            reply=ResumeItems,
            max_output_tokens=2_400,
            shrinkable=("code",),
            facts={"found": found, "bullets": bullets},
        ),
        ResumeItems,
        maker.session_id,
        MAX_WAIT,
    )
    questions: list[Question] = []
    for item in reply.items:
        index = item.bullet_number - 1
        if index not in found or not item.supported or checks[index]["status"] == "found":
            continue
        source = maker.source(item.path, item.start_line, item.end_line)
        if source is None:
            continue  # the AI's proof does not exist, so the line stays "not found"
        checks[index] |= {"status": "found", "source": source}
        points = clean_points(item.expected_points)
        question = Question("resume", item.question.strip(), item.area, item.topic.strip()[:80], points, source)
        if (
            len(questions) < MAX_QUESTIONS and points and usable_text(question.text)
            and names_exist(question.text, maker.files) and not checker.is_repeat(question)
        ):  # fmt: skip
            checker.add(question)
            questions.append(question)
            checks[index]["topic"] = question.topic
    return checks, questions
