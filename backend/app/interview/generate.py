"""Ask the AI for questions, then keep only those that plain code can verify."""

from pydantic import BaseModel

from ..llm.base import LLMRequest
from ..llm.client import LLMClient
from .excerpts import Excerpt, choose
from .levels import LEVEL_STYLE, LEVELS, ROLE_FOCUS, ROLES, Area
from .question import Question
from .repeats import RepeatChecker
from .verify import clean_points, code_source, names_exist, usable_text

BATCH = 6
CODE_TOKENS = 3_000
MAX_WAIT = 75  # preparing happens in the background, so a pause of about a minute is fine


class DraftQuestion(BaseModel):
    text: str
    area: Area
    topic: str
    path: str
    start_line: int
    end_line: int
    expected_points: list[str]


class DraftQuestions(BaseModel):
    questions: list[DraftQuestion]


class DraftCommon(BaseModel):
    text: str
    area: Area
    topic: str
    expected_points: list[str]


class DraftCommons(BaseModel):
    questions: list[DraftCommon]


CODE_PROMPT = """
You interview a student for a {role} internship about a project they built. Write {count} different questions \
about the code excerpts below. Focus on {focus}.
Level {level}: {style}
Rules:
- Each question is one or two short sentences in plain English, asked as a person would ask it.
- Each question must be about specific lines shown. Copy the path exactly, and give the first and last line \
number of the part it is about (at most 30 lines).
- Do not give away the answer. Do not mention line numbers in the question.
- topic: 2 to 5 words naming what is tested.
- expected_points: 2 to 4 short facts or reasons a good answer covers, based only on the code shown.
- live_page, if given, is text from the running app. Use it only to understand the project.
- Use different files where possible. Do not repeat or rephrase the questions in already_asked."""

COMMON_PROMPT = """
You interview a student for a {role} internship. Write {count} general questions that work for any student \
project, such as "What was the hardest bug?". Focus on {focus}. Use short, plain English.
- topic: 2 to 5 words. expected_points: 2 to 4 things a good answer covers.
- Do not repeat or rephrase the questions in already_asked."""


class QuestionMaker:
    def __init__(self, llm: LLMClient, files: dict[str, str], repo_url: str, commit: str, session_id: int):
        self.llm = llm
        self.files = files
        self.repo_url = repo_url
        self.commit = commit
        self.session_id = session_id

    def source(self, path: str, start: int, end: int) -> dict | None:
        return code_source(self.files, self.repo_url, self.commit, path, start, end)

    def code_questions(
        self, role: str, level: str, checker: RepeatChecker, context: str = ""
    ) -> list[Question]:
        """One AI call. Returns only verified, new questions, which may be fewer than asked for."""
        excerpts = choose(self.files, checker.times_asked, CODE_TOKENS)
        if not excerpts:
            return []
        data = {
            "code": "\n\n".join(piece.numbered for piece in excerpts),
            "already_asked": "\n".join(checker.short_list()) or "(none)",
        }
        if context:
            data["live_page"] = context
        drafts = self.llm.ask(
            LLMRequest(
                purpose="generate",
                system=CODE_PROMPT.format(
                    role=ROLES[role], focus=ROLE_FOCUS[role], count=BATCH, level=LEVELS[level], style=LEVEL_STYLE[level]
                ),
                data=data,
                reply=DraftQuestions,
                max_output_tokens=2_400,
                shrinkable=("code",),
                facts={"excerpts": excerpts, "count": BATCH, "level": level, "avoid": checker},
            ),
            DraftQuestions,
            self.session_id,
            MAX_WAIT,
        )
        good = []
        for draft in drafts.questions:
            question = self._verify(draft, excerpts)
            if question and not checker.is_repeat(question):
                checker.add(question)
                good.append(question)
        return good

    def _verify(self, draft: DraftQuestion, shown: list[Excerpt]) -> Question | None:
        source = self.source(draft.path, draft.start_line, draft.end_line)
        points = clean_points(draft.expected_points)
        was_shown = any(
            piece.path == draft.path and piece.start <= draft.end_line and draft.start_line <= piece.end
            for piece in shown
        )
        if not (source and was_shown and points and usable_text(draft.text) and names_exist(draft.text, self.files)):
            return None
        return Question("code", draft.text.strip(), draft.area, draft.topic.strip()[:80], points, source)

    def common_questions(self, role: str, count: int, checker: RepeatChecker) -> list[Question]:
        """Used only when every common question for this role has been answered."""
        drafts = self.llm.ask(
            LLMRequest(
                purpose="generate_common",
                system=COMMON_PROMPT.format(role=ROLES[role], focus=ROLE_FOCUS[role], count=count + 2),
                data={"already_asked": "\n".join(checker.short_list(40))},
                reply=DraftCommons,
                max_output_tokens=1_500,
                facts={"count": count + 2, "avoid": checker},
            ),
            DraftCommons,
            self.session_id,
            MAX_WAIT,
        )
        good = []
        for draft in drafts.questions:
            points = clean_points(draft.expected_points)
            question = Question("common", draft.text.strip(), draft.area, draft.topic.strip()[:80], points)
            if points and usable_text(draft.text) and not checker.is_repeat(question):
                checker.add(question)
                good.append(question)
        return good
