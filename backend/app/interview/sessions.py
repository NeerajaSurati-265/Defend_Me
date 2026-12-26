"""Create interviews and prepare their 10 questions."""

import json
import logging

from ..db import Connection, Database, dumps, iso, now
from ..errors import NotFound, UserError
from ..llm.base import LimitReached
from ..llm.client import LLMClient
from ..memory.gaps import GapService
from ..repo.service import ProjectService
from .follow_ups import attach
from .common import WALKTHROUGH, common_bank
from ..docs_source.questions import DocsService, docs_questions
from .generate import QuestionMaker
from .levels import COMMON_QUESTIONS, QUESTIONS_PER_INTERVIEW
from .question import Question
from .repeats import RepeatChecker
from .resume import check_resume, parse_bullets
from .reword import gap_questions
from .templates import template_common, template_questions

log = logging.getLogger("defend_it")

MAX_GENERATE_CALLS = 3
MAX_DOCS = 2


class SessionService:
    def __init__(self, db: Database, llm: LLMClient, projects: ProjectService, gaps: GapService, docs: DocsService):
        self.db = db
        self.llm = llm
        self.projects = projects
        self.gaps = gaps
        self.docs = docs
        # Preparing runs in this process. If the app stopped halfway, let the user try again.
        db.run(
            """UPDATE sessions SET status = 'failed', error = 'The app stopped while writing questions. Try again.'
               WHERE status = 'preparing'"""
        )

    # Create and prepare

    def create(self, owner: str, project_id: int, role: str, level: str, resume_text: str = "") -> int:
        project = self.projects.get(owner, project_id)
        if not self.projects.files(owner, project_id):
            raise UserError("No source code was found in this repo, so there is nothing to ask about.")
        return self.db.insert(
            "sessions", project_id=project_id, role=role, level=level, commit_sha=project["commit_sha"],
            status="preparing", created_at=now(), resume_bullets=dumps(parse_bullets(resume_text)),
        )  # fmt: skip

    def restart(self, owner: str, session_id: int) -> None:
        self.row(owner, session_id)
        changed = self.db.run(
            "UPDATE sessions SET status = 'preparing', error = NULL, retry_at = NULL WHERE id = ? AND status = 'failed'",
            session_id,
        )
        if not changed:
            raise UserError("This interview is already prepared or being prepared.", 409)

    def prepare(self, owner: str, session_id: int) -> None:
        """Runs in the background. Any failure is saved so the screen can explain it."""
        try:
            self._prepare(owner, session_id)
        except UserError as error:
            retry_at = iso(error.retry_at) if isinstance(error, LimitReached) else None
            self._fail(session_id, error.message, retry_at)
        except Exception:
            log.exception("Preparing session %s failed", session_id)
            self._fail(session_id, "Something went wrong while writing questions. Try again.", None)

    def _fail(self, session_id: int, message: str, retry_at: str | None) -> None:
        self.db.run(
            "UPDATE sessions SET status = 'failed', error = ?, retry_at = ? WHERE id = ?", message, retry_at, session_id
        )

    def _prepare(self, owner: str, session_id: int) -> None:
        session = self.row(owner, session_id)
        project = self.projects.get(owner, session["project_id"])
        project["live_text"] = self.projects.live_text(owner, project["id"])
        maker = QuestionMaker(
            self.llm, self.projects.files(owner, project["id"]), project["repo_url"], project["commit_sha"], session_id
        )
        checker = RepeatChecker(self.answered(owner, project["id"]))

        common = self._common(session, maker, checker)
        gaps = self._from_gaps(owner, session, maker)
        for question in gaps:
            checker.add(question)
        bullets = json.loads(session["resume_bullets"])
        checks, resume = check_resume(maker, bullets, session["role"], session["level"], checker) if bullets else ([], [])
        special = [*gaps, *resume]
        if session["level"] == "high":
            # Leave room for at least one new code question.
            room = QUESTIONS_PER_INTERVIEW - COMMON_QUESTIONS - len(special) - 1
            special += docs_questions(maker, self.docs, session["role"], checker, min(MAX_DOCS, room))
        code = self._from_code(
            session, project, maker, checker, QUESTIONS_PER_INTERVIEW - COMMON_QUESTIONS - len(special)
        )
        questions = [WALKTHROUGH, *common, *_mix(code, special)]
        if len(questions) < QUESTIONS_PER_INTERVIEW:
            raise UserError("This repo has too little code left to ask 10 new questions. Push more code or try another project.")
        with self.db.transaction() as c:
            for position, question in enumerate(questions, start=1):
                _insert_question(c, session_id, position, question)
            c.run(
                "UPDATE sessions SET status = 'active', resume_checks = ? WHERE id = ?", dumps(checks), session_id
            )

    def _from_gaps(self, owner: str, session: dict, maker: QuestionMaker) -> list[Question]:
        gaps = self.gaps.to_ask(owner, session["project_id"])
        wordings = {gap["id"]: self.gaps.earlier_wordings(owner, gap["id"]) for gap in gaps}
        return gap_questions(maker, gaps, wordings, session["role"], session["level"])

    def _common(self, session: dict, maker: QuestionMaker, checker: RepeatChecker) -> list[Question]:
        """Two common questions this project has not answered yet."""
        needed = COMMON_QUESTIONS - 1  # the walkthrough is always first
        chosen: list[Question] = []

        def take(candidates) -> None:
            for question in candidates:
                if len(chosen) < needed and not checker.is_repeat(question):
                    checker.add(question)
                    chosen.append(question)

        take(common_bank(session["role"]))
        if len(chosen) < needed:
            chosen += maker.common_questions(session["role"], needed - len(chosen), checker)[: needed - len(chosen)]
        take(template_common(maker.files))
        return chosen

    def _from_code(
        self, session: dict, project: dict, maker: QuestionMaker, checker: RepeatChecker, needed: int
    ) -> list[Question]:
        """Unused questions from earlier calls first, then new ones, then plain-code templates."""
        role, level = session["role"], session["level"]
        self._fill_pool(session, project, maker, checker, needed)
        chosen: list[Question] = []
        with self.db.transaction() as c:
            for row_id, question in self._pool(c, project, role, level):
                if len(chosen) < needed:
                    c.run("DELETE FROM question_pool WHERE id = ?", row_id)
                    chosen.append(question)
        for question in template_questions(maker.files, level, maker.source):
            if len(chosen) >= needed:
                break
            if not checker.is_repeat(question):
                checker.add(question)
                chosen.append(question)
        return chosen

    def _fill_pool(
        self, session: dict, project: dict, maker: QuestionMaker, checker: RepeatChecker, needed: int
    ) -> None:
        """Make sure enough unused questions are saved. Each call's result is kept, even if a later one fails."""
        role, level = session["role"], session["level"]
        ready = 0
        with self.db.transaction() as c:
            for row_id, question in self._pool(c, project, role, level):
                if checker.is_repeat(question):  # answered since it was written, at another level
                    c.run("DELETE FROM question_pool WHERE id = ?", row_id)
                else:
                    checker.add(question)
                    ready += 1
        for _ in range(MAX_GENERATE_CALLS):
            if ready >= needed:
                return
            new = maker.code_questions(role, level, checker, project["live_text"])
            with self.db.transaction() as c:
                for question in new:
                    c.insert(
                        "question_pool", project_id=project["id"], commit_sha=project["commit_sha"], role=role,
                        level=level, question=dumps(question.to_dict()),
                    )  # fmt: skip
            ready += len(new)

    def _pool(self, c: Connection, project: dict, role: str, level: str) -> list[tuple[int, Question]]:
        rows = c.all(
            """SELECT id, question FROM question_pool
               WHERE project_id = ? AND commit_sha = ? AND role = ? AND level = ? ORDER BY id""",
            project["id"], project["commit_sha"], role, level,
        )  # fmt: skip
        return [(row["id"], Question(**json.loads(row["question"]))) for row in rows]

    # Read

    def answered(self, owner: str, project_id: int) -> list[dict]:
        """Every answered question in this project, at any role or level, except the walkthrough."""
        rows = self.db.all(
            """SELECT q.text, q.topic, q.source_ref FROM questions q
               JOIN answers a ON a.question_id = q.id
               JOIN sessions s ON s.id = q.session_id
               JOIN projects p ON p.id = s.project_id
               WHERE p.id = ? AND p.owner_id = ? AND q.topic <> ? ORDER BY a.id""",
            project_id, owner, WALKTHROUGH.topic,
        )  # fmt: skip
        rows += self.db.all(
            """SELECT f.text, q.topic, NULL AS source_ref FROM follow_ups f
               JOIN questions q ON q.id = f.question_id
               JOIN sessions s ON s.id = q.session_id
               JOIN projects p ON p.id = s.project_id
               WHERE p.id = ? AND p.owner_id = ? AND f.answer_text IS NOT NULL ORDER BY f.id""",
            project_id, owner,
        )  # fmt: skip
        return [row | {"source_ref": json.loads(row["source_ref"] or "null")} for row in rows]

    def row(self, owner: str, session_id: int) -> dict:
        row = self.db.one(
            """SELECT s.*, p.repo_url FROM sessions s JOIN projects p ON p.id = s.project_id
               WHERE s.id = ? AND p.owner_id = ?""",
            session_id, owner,
        )  # fmt: skip
        if not row:
            raise NotFound("This interview")
        return row

    def view(self, owner: str, session_id: int) -> dict:
        row = self.row(owner, session_id)
        rows = self.db.all(
            """SELECT q.id, q.position, q.kind, q.text, a.text AS answer_text, a.status AS answer_status, a.verdict
               FROM questions q LEFT JOIN answers a ON a.question_id = q.id
               WHERE q.session_id = ? ORDER BY q.position""",
            session_id,
        )
        current = next((q for q in rows if q["answer_status"] != "judged"), None)
        if current:
            current = attach(self.db, [current])[0]
        return {
            "id": row["id"],
            "project_id": row["project_id"],
            "project_name": row["repo_url"].removeprefix("https://github.com/"),
            "role": row["role"],
            "level": row["level"],
            "status": row["status"],
            "error": row["error"],
            "retry_at": row["retry_at"],
            "created_at": row["created_at"],
            "total": len(rows),
            "verdicts": [q["verdict"] for q in rows if q["answer_status"] == "judged"],
            # Only the current question is sent, so later ones can't be read early.
            "current": current,
        }


def _mix(code: list[Question], special: list[Question]) -> list[Question]:
    """Spread gap and resume questions between the code questions."""
    mixed, special = [], list(special)
    for i, question in enumerate(code):
        mixed.append(question)
        if special and i % 2 == 0:
            mixed.append(special.pop(0))
    return mixed + special


def _insert_question(c: Connection, session_id: int, position: int, question: Question) -> int:
    return c.insert(
        "questions", session_id=session_id, position=position, kind=question.kind, text=question.text,
        area=question.area, topic=question.topic, source_ref=dumps(question.source_ref),
        expected_points=dumps(question.expected_points), gap_id=question.gap_id,
    )  # fmt: skip

