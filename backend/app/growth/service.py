"""Load saved answers for one project, role and level, and hand them to the calculations."""

import json

from ..db import Database
from ..errors import UserError
from ..interview.common import WALKTHROUGH
from ..memory.gaps import GapService
from ..repo.service import ProjectService
from ..report.counts import count_results
from .calculate import DEFAULT_TARGET, QUESTIONS, growth, sort_gaps


class GrowthService:
    def __init__(self, db: Database, projects: ProjectService, gaps: GapService):
        self.db = db
        self.projects = projects
        self.gaps = gaps

    def view(self, owner: str, project_id: int, role: str | None = None, level: str | None = None) -> dict:
        project = self.projects.get(owner, project_id)
        choices = self.db.all(
            """SELECT s.role, s.level, COUNT(*) AS interviews, MAX(s.id) AS latest
               FROM sessions s JOIN projects p ON p.id = s.project_id
               WHERE p.id = ? AND p.owner_id = ? AND s.status = 'completed'
               GROUP BY s.role, s.level ORDER BY latest DESC""",
            project_id, owner,
        )  # fmt: skip
        if role is None or level is None:  # open on the most recent kind of interview
            role = choices[0]["role"] if choices else "ai"
            level = choices[0]["level"] if choices else "simple"
        rows = self.db.all(
            """SELECT s.id AS session_id, s.completed_at, q.area, q.topic, a.verdict, a.text, a.clarity_notes
               FROM sessions s
               JOIN projects p ON p.id = s.project_id
               JOIN questions q ON q.session_id = s.id
               JOIN answers a ON a.question_id = q.id
               WHERE p.id = ? AND p.owner_id = ? AND s.role = ? AND s.level = ? AND s.status = 'completed'
               ORDER BY s.completed_at, s.id, q.position""",
            project_id, owner, role, level,
        )  # fmt: skip
        by_session: dict[int, list[dict]] = {}
        for row in rows:
            row["clarity"] = json.loads(row["clarity_notes"] or "null")
            by_session.setdefault(row["session_id"], []).append(row)
        interviews = [
            {"id": session_id, "date": answers[0]["completed_at"], "counts": count_results(answers)}
            for session_id, answers in by_session.items()
        ]
        walkthroughs = [
            {"session_id": r["session_id"], "date": r["completed_at"], "text": r["text"], "verdict": r["verdict"]}
            for r in rows
            if r["topic"] == WALKTHROUGH.topic
        ]
        return {
            "project_id": project_id,
            "project_name": project["name"],
            "role": role,
            "level": level,
            "choices": [{k: c[k] for k in ("role", "level", "interviews")} for c in choices],
            **growth(interviews, self._target(project_id, role, level), walkthroughs),
            # Gaps belong to the project, so they are the same for every role and level.
            "gaps": sort_gaps(self.gaps.search(owner, project_id)),
        }

    def _target(self, project_id: int, role: str, level: str) -> int:
        row = self.db.one(
            "SELECT target FROM growth_targets WHERE project_id = ? AND role = ? AND level = ?", project_id, role, level
        )
        return row["target"] if row else DEFAULT_TARGET

    def set_target(self, owner: str, project_id: int, role: str, level: str, target: int) -> dict:
        self.projects.get(owner, project_id)
        if not 1 <= target <= QUESTIONS:
            raise UserError(f"Choose a target from 1 to {QUESTIONS} clear answers.")
        self.db.run(
            """INSERT INTO growth_targets (project_id, role, level, target) VALUES (?, ?, ?, ?)
               ON CONFLICT (project_id, role, level) DO UPDATE SET target = excluded.target""",
            project_id, role, level, target,
        )  # fmt: skip
        return self.view(owner, project_id, role, level)

    def summary(self, owner: str) -> dict | None:
        """The small summary on the home page: the project of my latest finished interview."""
        row = self.db.one(
            """SELECT s.project_id, s.role, s.level FROM sessions s JOIN projects p ON p.id = s.project_id
               WHERE p.owner_id = ? AND s.status = 'completed' ORDER BY s.completed_at DESC, s.id DESC LIMIT 1""",
            owner,
        )
        return self.view(owner, row["project_id"], row["role"], row["level"]) if row else None
