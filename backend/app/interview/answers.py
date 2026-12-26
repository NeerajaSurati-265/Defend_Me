"""Take answers one question at a time and get them judged. Every answer is saved before the AI is called."""

import json

from ..db import Database, DuplicateRow, dumps, iso, now
from ..errors import NotFound, UserError
from ..llm.base import LimitReached, LLMError
from ..llm.client import LLMClient
from ..memory.gaps import record_verdict
from .follow_ups import MAX_FOLLOW_UPS, attach, usable_follow_up
from .judge import judge

MAX_ANSWER_CHARS = 5_000


class AnswerService:
    def __init__(self, db: Database, llm: LLMClient):
        self.db = db
        self.llm = llm
        # If the app stopped while judging, the answer is still saved and can be judged again.
        db.run("UPDATE answers SET status = 'pending' WHERE status = 'judging'")

    def submit(self, owner: str, question_id: int, text: str, input_mode: str) -> dict:
        question = self._question(owner, question_id)
        text = _checked(text)
        if question["answer_id"] is None:
            if question["session_status"] != "active" or question["position"] != self._current(question["session_id"]):
                raise UserError("This is not the current question. Reload the page to continue.", 409)
            try:
                self.db.insert(
                    "answers", question_id=question_id, text=text, input_mode=input_mode, status="pending",
                    created_at=now(),
                )  # fmt: skip
            except DuplicateRow:
                pass  # a double click; the first answer counts
        return self.judge(owner, question_id)

    def reply(self, owner: str, question_id: int, follow_up_id: int, text: str, input_mode: str) -> dict:
        """Answer a follow-up. Safe to call twice: the first answer counts."""
        question = self._question(owner, question_id)
        text = _checked(text)
        if not any(f["id"] == follow_up_id for f in question["follow_ups"]):
            raise NotFound("This follow-up question")
        with self.db.transaction() as c:
            saved = c.run(
                "UPDATE follow_ups SET answer_text = ?, input_mode = ? WHERE id = ? AND answer_text IS NULL",
                text, input_mode, follow_up_id,
            )  # fmt: skip
            if saved:
                c.run("UPDATE answers SET status = 'pending' WHERE id = ? AND status = 'follow_up'", question["answer_id"])
        return self.judge(owner, question_id)

    def judge(self, owner: str, question_id: int) -> dict:
        """Judge a saved answer. Safe to call again: a judged answer is returned as it is."""
        row = self._question(owner, question_id)
        if row["answer_id"] is None:
            raise NotFound("An answer to this question")
        claimed = self.db.run("UPDATE answers SET status = 'judging' WHERE id = ? AND status = 'pending'", row["answer_id"])
        if not claimed:
            return self.view(owner, question_id)
        follow_ups = row["follow_ups"]
        may_follow_up = row["level"] == "high" and len(follow_ups) < MAX_FOLLOW_UPS
        voice = "voice" in (row["input_mode"], *(f["input_mode"] for f in follow_ups))
        try:
            result = judge(
                self.llm, question=row, source=json.loads(row["source_ref"]), points=json.loads(row["expected_points"]),
                answer=row["answer_text"], input_mode="voice" if voice else "typed", role=row["role"], level=row["level"],
                session_id=row["session_id"], follow_ups=follow_ups, may_follow_up=may_follow_up,
            )  # fmt: skip
        except LLMError as error:
            self._release(row["answer_id"])
            retry_at = iso(error.retry_at) if isinstance(error, LimitReached) else None
            return self.view(owner, question_id) | {"error": error.message, "retry_at": retry_at}
        except BaseException:
            self._release(row["answer_id"])
            raise
        # Only a vague answer gets a follow-up. "I don't know" is already a clear gap.
        if result["verdict"] == "Partly clear" and usable_follow_up(result["follow_up"], row["text"], follow_ups):
            self._ask_more(row, result["follow_up"])
        else:
            self._save(row, result)
        return self.view(owner, question_id)

    def _ask_more(self, row: dict, text: str) -> None:
        """The verdict is not shown yet, because it would give away what is missing."""
        with self.db.transaction() as c:
            c.insert(
                "follow_ups", question_id=row["id"], position=len(row["follow_ups"]) + 1, text=text, created_at=now()
            )
            c.run("UPDATE answers SET status = 'follow_up' WHERE id = ?", row["answer_id"])

    def _save(self, row: dict, result: dict) -> None:
        with self.db.transaction() as c:
            c.run(
                """UPDATE answers SET status = 'judged', verdict = ?, reason = ?, recommended_answer = ?,
                   clarity_notes = ?, judged_at = ? WHERE id = ?""",
                result["verdict"], result["reason"], result["recommended_answer"], dumps(result["clarity"]), now(),
                row["answer_id"],
            )  # fmt: skip
            record_verdict(c, row["project_id"], row, result["verdict"])
            left = c.one(
                """SELECT COUNT(*) AS n FROM questions q LEFT JOIN answers a ON a.question_id = q.id
                   WHERE q.session_id = ? AND (a.id IS NULL OR a.status <> 'judged')""",
                row["session_id"],
            )
            if left and left["n"] == 0:
                c.run("UPDATE sessions SET status = 'completed', completed_at = ? WHERE id = ?", now(), row["session_id"])

    def _release(self, answer_id: int) -> None:
        self.db.run("UPDATE answers SET status = 'pending' WHERE id = ? AND status = 'judging'", answer_id)

    def _current(self, session_id: int) -> int | None:
        row = self.db.one(
            """SELECT MIN(q.position) AS position FROM questions q LEFT JOIN answers a ON a.question_id = q.id
               WHERE q.session_id = ? AND (a.id IS NULL OR a.status <> 'judged')""",
            session_id,
        )
        return row and row["position"]

    def _question(self, owner: str, question_id: int) -> dict:
        row = self.db.one(
            """SELECT q.*, s.project_id, s.role, s.level, s.status AS session_status, a.id AS answer_id, a.text AS answer_text,
                      a.status AS answer_status, a.verdict, a.reason, a.recommended_answer, a.clarity_notes, a.input_mode
               FROM questions q
               JOIN sessions s ON s.id = q.session_id
               JOIN projects p ON p.id = s.project_id
               LEFT JOIN answers a ON a.question_id = q.id
               WHERE q.id = ? AND p.owner_id = ?""",
            question_id, owner,
        )  # fmt: skip
        if not row:
            raise NotFound("This question")
        return attach(self.db, [row])[0]

    def view(self, owner: str, question_id: int) -> dict:
        return answer_view(self._question(owner, question_id))


def _checked(text: str) -> str:
    text = text.strip()
    if not text:
        raise UserError("Write or say an answer first. \"I don't know\" is a fine answer too.")
    if len(text) > MAX_ANSWER_CHARS:
        raise UserError(f"Keep your answer under {MAX_ANSWER_CHARS} characters. In an interview, shorter is better.")
    return text


def answer_view(row: dict) -> dict:
    """What the screen may see. Source and recommended answer appear only once the answer is judged."""
    judged = row["answer_status"] == "judged"
    return {
        "question_id": row["id"],
        "position": row["position"],
        "kind": row["kind"],
        "question": row["text"],
        "area": row["area"],
        "topic": row["topic"] if judged else None,
        "text": row["answer_text"],
        "follow_ups": [{k: f[k] for k in ("id", "text", "answer_text")} for f in row["follow_ups"]],
        "status": row["answer_status"],
        "verdict": row["verdict"] if judged else None,
        "reason": row["reason"] if judged else None,
        "recommended_answer": row["recommended_answer"] if judged else None,
        "source": json.loads(row["source_ref"]) if judged else None,
        "clarity": json.loads(row["clarity_notes"] or "null") if judged else None,
        "error": None,
        "retry_at": None,
    }
