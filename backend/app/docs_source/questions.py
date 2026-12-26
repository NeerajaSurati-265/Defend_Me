"""Docs questions for the High level: official docs linked to the code that uses the library."""

import logging
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

from pydantic import BaseModel

from ..db import Database, now
from ..errors import UserError
from ..interview.excerpts import Excerpt
from ..interview.generate import MAX_WAIT, QuestionMaker
from ..interview.levels import ROLES
from ..interview.question import Question
from ..interview.repeats import RepeatChecker, words
from ..interview.verify import clean_points, names_exist, usable_text
from ..live.fetch import Page
from ..live.page import PageReader
from ..llm.base import LLMRequest
from ..llm.tokens import count_tokens
from .libraries import Library, code_using, detect

log = logging.getLogger("defend_it")

KEEP_DAYS = 30
MAX_PAGE_CHARS = 120_000
MIN_PAGE_CHARS = 500
PART_LINES = 14
DOCS_TOKENS = 900


class DocsService:
    """Reads pages from the fixed list only, and keeps them for a month."""

    def __init__(self, db: Database, read_page: PageReader):
        self.db = db
        self.read_page = read_page

    def page(self, library: str, url: str) -> Page | None:
        """None when the page can't be read. Then the library is skipped; nothing is guessed."""
        saved = self.db.one("SELECT * FROM docs_pages WHERE url = ?", url)
        old = (datetime.now(UTC) - timedelta(days=KEEP_DAYS)).isoformat()
        if saved and saved["fetched_at"] > old:
            return Page(url, saved["title"], saved["text"])
        try:
            page = self.read_page(url, urlsplit(url).hostname)
        except UserError as problem:
            log.warning("Docs page %s could not be read: %s", url, problem.message)
            return Page(url, saved["title"], saved["text"]) if saved else None
        text = page.text[:MAX_PAGE_CHARS]
        if len(text) < MIN_PAGE_CHARS:
            return None
        self.db.run(
            """INSERT INTO docs_pages (url, library, title, text, fetched_at) VALUES (?, ?, ?, ?, ?)
               ON CONFLICT (url) DO UPDATE SET title = excluded.title, text = excluded.text,
               fetched_at = excluded.fetched_at""",
            url, library, page.title, text, now(),
        )  # fmt: skip
        return Page(url, page.title, text)


@dataclass(frozen=True)
class Pair:
    library: str
    url: str
    title: str
    docs: str  # the part of the page closest to the code
    code: Excerpt


class DraftDocs(BaseModel):
    library_number: int
    text: str
    docs_quote: str
    path: str
    start_line: int
    end_line: int
    topic: str
    expected_points: list[str]


class DraftDocsQuestions(BaseModel):
    questions: list[DraftDocs]


PROMPT = """
You are a tough but polite interviewer for a {role} internship. For each numbered library below you get a part of \
its official docs and the student's code that uses it. Write one question for each library that links the two, such \
as "The docs describe two index types. Why did you use this one?".
- Use only what the docs text says. If it has nothing to do with the code, leave that library out.
- One or two short sentences in plain English. Do not give away the answer.
- docs_quote: 6 to 30 words copied exactly from the docs text, showing what the question is based on.
- path, start_line, end_line: the exact lines of the student's code the question is about.
- topic: 2 to 5 words. expected_points: 2 to 4 short facts from the docs or the code a good answer covers.
- Do not repeat the questions in already_asked."""


def docs_questions(
    maker: QuestionMaker, docs: DocsService, role: str, checker: RepeatChecker, most: int
) -> list[Question]:
    if most <= 0:
        return []
    pairs = _pairs(maker.files, docs, checker, most)
    if not pairs:
        return []
    text = "\n\n".join(
        f"LIBRARY {i}: {pair.library}\nDOCS ({pair.title}):\n{pair.docs}\nCODE:\n{pair.code.numbered}"
        for i, pair in enumerate(pairs, start=1)
    )
    reply = maker.llm.ask(
        LLMRequest(
            purpose="docs",
            system=PROMPT.format(role=ROLES[role]),
            data={"libraries": text, "already_asked": "\n".join(checker.short_list()) or "(none)"},
            reply=DraftDocsQuestions,
            max_output_tokens=1_600,
            shrinkable=("libraries",),
            facts={"pairs": pairs},
        ),
        DraftDocsQuestions,
        maker.session_id,
        MAX_WAIT,
    )
    good: list[Question] = []
    for draft in reply.questions:
        pair = pairs[draft.library_number - 1] if 1 <= draft.library_number <= len(pairs) else None
        question = pair and _verify(maker, draft, pair)
        if question and not checker.is_repeat(question):
            checker.add(question)
            good.append(question)
    return good[:most]


def _pairs(files: dict[str, str], docs: DocsService, checker: RepeatChecker, most: int) -> list[Pair]:
    """Up to `most` libraries. Docs pages asked about least come first."""
    options: list[tuple[int, int, Library, str, Excerpt]] = []
    for order, library in enumerate(detect(files)):
        code = code_using(files, library)
        if code:
            url = min(library.pages, key=checker.times_docs_used)
            options.append((checker.times_docs_used(url), order, library, url, code))
    options.sort(key=lambda option: option[:2])
    pairs: list[Pair] = []
    for _, _, library, url, code in options:
        if len(pairs) == most:
            break
        page = docs.page(library.name, url)
        if page:
            pairs.append(Pair(library.name, url, page.title, closest_part(page.text, code.text), code))
    return pairs


def closest_part(text: str, code: str) -> str:
    """The part of a page that shares the most words with the code. Menus score low because their lines are short."""
    lines = text.split("\n")
    parts = [lines[i : i + PART_LINES] for i in range(0, len(lines), PART_LINES // 2)]
    wanted = words(code)

    def score(part: list[str]) -> float:
        prose = [line for line in part if len(line.split()) >= 6]
        return len(words(" ".join(part)) & wanted) + 2 * len(prose) if prose else 0

    best = max(parts, key=score)
    start = parts.index(best) * (PART_LINES // 2)
    kept, used = [], 0
    for line in lines[start:]:
        cost = count_tokens(line) + 1
        if used + cost > DOCS_TOKENS:
            break
        kept.append(line)
        used += cost
    return "\n".join(kept)


def _plain(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.lower()))


def _verify(maker: QuestionMaker, draft: DraftDocs, pair: Pair) -> Question | None:
    """The docs sentence and the code lines must both exist."""
    quote = " ".join(draft.docs_quote.split()).strip("\"'“”")
    source = maker.source(draft.path, draft.start_line, draft.end_line)
    points = clean_points(draft.expected_points)
    in_code = draft.path == pair.code.path and draft.start_line <= pair.code.end and pair.code.start <= draft.end_line
    in_docs = 5 <= len(quote.split()) <= 60 and _plain(quote) in _plain(pair.docs)
    known = maker.files | {"docs": pair.docs}
    if not (source and in_code and in_docs and points and usable_text(draft.text) and names_exist(draft.text, known)):
        return None
    source |= {"type": "docs", "docs": {"library": pair.library, "title": pair.title, "url": pair.url, "quote": quote}}
    return Question("docs", draft.text.strip(), "Tools and docs", draft.topic.strip()[:80], points, source)
