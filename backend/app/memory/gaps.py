"""Remember what I could not explain, and decide when it is fixed. Plain code only."""

import json

from ..db import Connection, Database, now
from ..interview.common import WALKTHROUGH
from ..interview.repeats import SAME_TOPIC, same_place, similarity

CLEARS_TO_FIX = 2


def record_verdict(c: Connection, project_id: int, question: dict, verdict: str) -> None:
    """Update gaps after a verdict, in the same transaction that saves it.

    Gap: opens a gap, or counts another miss and resets the clear answers.
    Clear: two clear answers in different interviews fix it.
    Partly clear: changes nothing.
    """
    gap = _find(c, project_id, question)
    if gap is None:
        if verdict == "Gap":
            gap_id = c.insert(
                "gaps", project_id=project_id, topic=question["topic"], area=question["area"],
                source_ref=question["source_ref"], expected_points=question["expected_points"],
                question=question["text"], times_missed=1, clear_count=0, last_asked=now(), status="open",
            )  # fmt: skip
            _event(c, gap_id, question, "opened")
        return

    status, missed, clears, event = gap["status"], gap["times_missed"], gap["clear_count"], "partly"
    if verdict == "Gap":
        event = "missed" if status == "open" else "reopened"
        status, missed, clears = "open", missed + 1, 0
    elif verdict == "Clear":
        already = c.one(
            "SELECT 1 AS yes FROM gap_events WHERE gap_id = ? AND session_id = ? AND event IN ('clear', 'fixed')",
            gap["id"], question["session_id"],
        )  # fmt: skip
        event = "clear"
        if status == "open" and not already:
            clears += 1
            if clears >= CLEARS_TO_FIX:
                status, event = "fixed", "fixed"
    c.run(
        "UPDATE gaps SET status = ?, times_missed = ?, clear_count = ?, question = ?, last_asked = ? WHERE id = ?",
        status, missed, clears, question["text"], now(), gap["id"],
    )  # fmt: skip
    _event(c, gap["id"], question, event)


def _event(c: Connection, gap_id: int, question: dict, event: str) -> None:
    c.insert(
        "gap_events", gap_id=gap_id, session_id=question["session_id"], question_id=question["id"], event=event,
        created_at=now(),
    )  # fmt: skip


def _find(c: Connection, project_id: int, question: dict) -> dict | None:
    """The gap this question belongs to: linked directly, or the same topic in the same place."""
    if question["gap_id"]:
        return c.one("SELECT * FROM gaps WHERE id = ? AND project_id = ?", question["gap_id"], project_id)
    source = json.loads(question["source_ref"])
    for gap in c.all("SELECT * FROM gaps WHERE project_id = ? ORDER BY id", project_id):
        gap_source = json.loads(gap["source_ref"])
        if source is None and gap_source is None and gap["topic"] == question["topic"]:
            return gap
        if same_place(source, gap_source) and similarity(gap["topic"], question["topic"]) >= SAME_TOPIC:
            return gap
    return None


def compare_with_last_time(c: Connection, project_id: int, session_id: int) -> dict:
    """What changed in this interview. Called once, right after it ends, and saved with the report."""
    earlier = c.one(
        "SELECT COUNT(*) AS n FROM sessions WHERE project_id = ? AND status = 'completed' AND id <> ?",
        project_id, session_id,
    )  # fmt: skip
    events = c.all(
        """SELECT g.id, g.topic, g.status, e.event FROM gap_events e JOIN gaps g ON g.id = e.gap_id
           WHERE e.session_id = ? AND g.project_id = ? ORDER BY e.id""",
        session_id, project_id,
    )  # fmt: skip
    new = {e["id"]: e["topic"] for e in events if e["event"] == "opened"}
    fixed = [e["topic"] for e in events if e["event"] == "fixed" and e["status"] == "fixed"]
    still_open = c.all("SELECT id, topic FROM gaps WHERE project_id = ? AND status = 'open' ORDER BY id", project_id)
    return {
        "first": not earlier or earlier["n"] == 0,
        "fixed": fixed,
        "still_open": [g["topic"] for g in still_open if g["id"] not in new],
        "new": list(new.values()),
    }


class GapService:
    def __init__(self, db: Database):
        self.db = db

    def search(self, owner: str, project_id: int | None = None, status: str | None = None) -> list[dict]:
        """Most missed first, then the one not asked for the longest time."""
        rows = self.db.all(
            """SELECT g.*, p.repo_url,
                      (SELECT COUNT(DISTINCT e.session_id) FROM gap_events e
                       WHERE e.gap_id = g.id AND e.event IN ('opened', 'missed', 'reopened')) AS sessions_missed
               FROM gaps g JOIN projects p ON p.id = g.project_id
               WHERE p.owner_id = ? AND (? IS NULL OR p.id = ?) AND (? IS NULL OR g.status = ?)
               ORDER BY g.times_missed DESC, g.last_asked, g.id""",
            owner, project_id, project_id, status, status,
        )  # fmt: skip
        return [
            {
                "id": row["id"],
                "project_id": row["project_id"],
                "project_name": row["repo_url"].removeprefix("https://github.com/"),
                "topic": row["topic"],
                "area": row["area"],
                "question": row["question"],
                "source": json.loads(row["source_ref"]),
                "expected_points": json.loads(row["expected_points"]),
                "status": row["status"],
                "times_missed": row["times_missed"],
                "clear_count": row["clear_count"],
                "keeps_coming_back": row["sessions_missed"] >= 2,
                "last_asked": row["last_asked"],
            }
            for row in rows
        ]

    def to_ask(self, owner: str, project_id: int) -> list[dict]:
        """Open gaps for the next interview. The walkthrough is always asked anyway."""
        return [gap for gap in self.search(owner, project_id, "open") if gap["topic"] != WALKTHROUGH.topic]

    def earlier_wordings(self, owner: str, gap_id: int) -> list[str]:
        rows = self.db.all(
            """SELECT DISTINCT q.text FROM gap_events e JOIN questions q ON q.id = e.question_id
               JOIN gaps g ON g.id = e.gap_id JOIN projects p ON p.id = g.project_id
               WHERE g.id = ? AND p.owner_id = ?""",
            gap_id, owner,
        )  # fmt: skip
        return [row["text"] for row in rows]


