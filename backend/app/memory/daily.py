"""One question a day. It comes from saved data and a local file, so it costs no AI credits."""

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from ..db import Database, dumps, now
from ..errors import NotFound, UserError
from .gaps import GapService

QUESTIONS_FILE = Path(__file__).parents[1] / "data" / "general_questions.json"
DEFAULT_ROLE = "ai"


class DailyService:
    def __init__(self, db: Database, gaps: GapService, questions: list[dict] | None = None):
        self.db = db
        self.gaps = gaps
        self.questions = questions if questions is not None else json.loads(QUESTIONS_FILE.read_text())

    def today(self, owner: str, day: str) -> dict:
        """The question for this day. The first request chooses it, and it then stays the same."""
        check_day(day)
        row = self._row(owner, day)
        if row is None:
            role = self._role(owner)
            question = self._from_gap(owner, day) or self._general(owner, role)
            self.db.run(
                """INSERT INTO daily_questions (owner_id, date, role, question, created_at) VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT (owner_id, date) DO NOTHING""",
                owner, day, role, dumps(question), now(),
            )  # fmt: skip
            row = self._row(owner, day)
        assert row
        return _view(row)

    def answer(self, owner: str, day: str, text: str) -> dict:
        check_day(day)
        if not text.strip():
            raise UserError("Write an answer first. The explanation comes after it.")
        if self._row(owner, day) is None:
            raise NotFound("Today's question")
        self.db.run(
            """UPDATE daily_questions SET answer_text = ?, answered_at = ?
               WHERE owner_id = ? AND date = ? AND answer_text IS NULL""",
            text.strip()[:5_000], now(), owner, day,
        )  # fmt: skip
        return self.today(owner, day)

    def _row(self, owner: str, day: str) -> dict | None:
        return self.db.one("SELECT * FROM daily_questions WHERE owner_id = ? AND date = ?", owner, day)

    def _role(self, owner: str) -> str:
        """The role of my latest interview."""
        row = self.db.one(
            """SELECT s.role FROM sessions s JOIN projects p ON p.id = s.project_id
               WHERE p.owner_id = ? ORDER BY s.id DESC LIMIT 1""",
            owner,
        )
        return row["role"] if row else DEFAULT_ROLE

    def _used(self, owner: str) -> list[str]:
        """Ids of earlier daily questions, oldest first."""
        rows = self.db.all("SELECT question FROM daily_questions WHERE owner_id = ? ORDER BY date", owner)
        return [json.loads(row["question"])["id"] for row in rows]

    def _from_gap(self, owner: str, day: str) -> dict | None:
        """The most missed open gap that was not the question on one of the last days."""
        used = self._used(owner)
        gaps = self.gaps.search(owner, status="open")
        if not gaps:
            return None
        gap = min(gaps, key=lambda g: _last_use(used, f"gap-{g['id']}"))
        if used and used[-1] == f"gap-{gap['id']}":
            return None  # a single gap would otherwise be the question every day
        return {
            "id": f"gap-{gap['id']}",
            "kind": "gap",
            "question": gap["question"],
            "area": gap["area"],
            "project_name": gap["project_name"],
            "points": gap["expected_points"],
            "source": gap["source"],
        }

    def _general(self, owner: str, role: str) -> dict:
        """Reviewed questions first, then the one used longest ago."""
        used = self._used(owner)
        options = [q for q in self.questions if q["role"] == role]
        chosen = min(options, key=lambda q: (_last_use(used, q["id"]), not q["reviewed"]))
        return {
            "id": chosen["id"],
            "kind": "general",
            "question": chosen["question"],
            "area": chosen["area"],
            "explanation": chosen["explanation"],
            "reviewed": chosen["reviewed"],
        }


def _last_use(used: list[str], question_id: str) -> int:
    """-1 if never used, otherwise higher for more recent use."""
    return max((i for i, item in enumerate(used) if item == question_id), default=-1)


def check_day(day: str) -> None:
    """The browser sends its own date, because the server may be in another time zone."""
    try:
        wanted = date.fromisoformat(day)
    except ValueError:
        raise UserError("The date must look like 2027-01-31.")
    if abs(wanted - datetime.now(UTC).date()) > timedelta(days=1):
        raise UserError("Only today's question can be opened. Check the date on this device.")


def _view(row: dict) -> dict:
    question = json.loads(row["question"])
    answered = row["answer_text"] is not None
    hidden = () if answered else ("explanation", "points", "source")  # answer first, then see it
    return {k: v for k, v in question.items() if k not in hidden} | {
        "date": row["date"],
        "answered": answered,
        "answer_text": row["answer_text"],
    }
