"""Create, save and show reports, and list past interviews."""

import json

from ..db import Database, dumps, iso, now
from ..errors import UserError
from ..interview.answers import answer_view
from ..interview.follow_ups import attach
from ..interview.sessions import SessionService
from ..llm.base import LimitReached, LLMError
from ..llm.client import LLMClient
from ..memory.gaps import compare_with_last_time
from .counts import count_results
from .write import resume_risks, write_report


class ReportService:
    def __init__(self, db: Database, llm: LLMClient, sessions: SessionService):
        self.db = db
        self.llm = llm
        self.sessions = sessions
        db.run("UPDATE reports SET status = 'counted' WHERE status = 'writing'")

    def create(self, owner: str, session_id: int) -> dict:
        """Save the counts, then ask the AI for the explanations. Safe to call again."""
        session = self.sessions.row(owner, session_id)
        if session["status"] != "completed":
            raise UserError("Finish all 10 questions first. The report comes after the last one.", 409)
        answers = self.answers(session_id)
        risks = resume_risks(json.loads(session["resume_checks"]), answers)
        with self.db.transaction() as c:
            counts = count_results(answers) | {
                "compared": compare_with_last_time(c, session["project_id"], session_id),
                "resume_checked": len(json.loads(session["resume_checks"])),
            }
            c.run(
                """INSERT INTO reports (session_id, counts, status, created_at) VALUES (?, ?, 'counted', ?)
                   ON CONFLICT (session_id) DO NOTHING""",
                session_id, dumps(counts), now(),
            )  # fmt: skip
        claimed = self.db.run(
            "UPDATE reports SET status = 'writing' WHERE session_id = ? AND status = 'counted'", session_id
        )
        if not claimed:
            return self.view(owner, session_id)
        try:
            content = write_report(self.llm, session, answers, risks)
        except LLMError as error:
            self._release(session_id)
            retry_at = iso(error.retry_at) if isinstance(error, LimitReached) else None
            return self.view(owner, session_id) | {"error": error.message, "retry_at": retry_at}
        except BaseException:
            self._release(session_id)
            raise
        self.db.run(
            "UPDATE reports SET status = 'done', content = ? WHERE session_id = ?", dumps(content), session_id
        )
        return self.view(owner, session_id)

    def _release(self, session_id: int) -> None:
        self.db.run("UPDATE reports SET status = 'counted' WHERE session_id = ? AND status = 'writing'", session_id)

    def view(self, owner: str, session_id: int) -> dict:
        session = self.sessions.row(owner, session_id)
        report = self.db.one("SELECT * FROM reports WHERE session_id = ?", session_id)
        tokens = self.db.one("SELECT SUM(prompt_tokens + completion_tokens) AS n FROM llm_usage WHERE session_id = ?", session_id)
        return {
            "session_id": session_id,
            "project_id": session["project_id"],
            "project_name": session["repo_url"].removeprefix("https://github.com/"),
            "role": session["role"],
            "level": session["level"],
            "session_status": session["status"],
            "completed_at": session["completed_at"],
            "status": report["status"] if report else "none",
            "counts": json.loads(report["counts"]) if report else None,
            "content": json.loads(report["content"]) if report and report["content"] else None,
            "answers": self.answers(session_id) if report else [],
            "tokens_used": (tokens and tokens["n"]) or 0,
            "error": None,
            "retry_at": None,
        }

    def answers(self, session_id: int) -> list[dict]:
        """Judged answers of an interview whose owner was already checked."""
        rows = self.db.all(
            """SELECT q.*, a.text AS answer_text, a.status AS answer_status, a.verdict, a.reason, a.recommended_answer, a.clarity_notes
               FROM questions q JOIN answers a ON a.question_id = q.id
               WHERE q.session_id = ? AND a.status = 'judged' ORDER BY q.position""",
            session_id,
        )
        return [answer_view(row) for row in attach(self.db, rows)]

    def history(self, owner: str, project_id: int | None = None) -> list[dict]:
        rows = self.db.all(
            """SELECT s.id, s.project_id, p.repo_url, s.role, s.level, s.status, s.created_at, s.completed_at,
                      SUM(a.status = 'judged') AS answered, SUM(a.verdict = 'Clear') AS clear,
                      SUM(a.verdict = 'Partly clear') AS partly, SUM(a.verdict = 'Gap') AS gap
               FROM sessions s
               JOIN projects p ON p.id = s.project_id
               LEFT JOIN questions q ON q.session_id = s.id
               LEFT JOIN answers a ON a.question_id = q.id
               WHERE p.owner_id = ? AND (? IS NULL OR p.id = ?)
               GROUP BY s.id ORDER BY s.id DESC""",
            owner, project_id, project_id,
        )  # fmt: skip
        return [
            {k: v for k, v in row.items() if k != "repo_url"}
            | {"project_name": row["repo_url"].removeprefix("https://github.com/")}
            | {key: row[key] or 0 for key in ("answered", "clear", "partly", "gap")}
            for row in rows
        ]
