"""Open a project: fetch, filter, map and save it for one owner."""

import json

from ..db import Database, dumps, now
from ..errors import NotFound
from ..live.page import PageReader, read_live_page
from .fetch import Fetcher
from .map import build_map
from .url import parse_repo_url


class ProjectService:
    def __init__(self, db: Database, fetch: Fetcher, read_page: PageReader):
        self.db = db
        self.fetch = fetch
        self.read_page = read_page

    def open(self, owner: str, repo_url: str, live_url: str = "") -> dict:
        repo = parse_repo_url(repo_url)
        live = read_live_page(self.read_page, live_url)  # a blocked address stops here
        existing = self.db.one(
            "SELECT id, commit_sha FROM projects WHERE owner_id = ? AND repo_url = ?", owner, repo.url
        )
        fetched = self.fetch(repo, existing["commit_sha"] if existing else None)
        if fetched is None and existing:  # same commit, so the saved map is still right
            self._save_live(owner, existing["id"], live)
            return self.get(owner, existing["id"])
        assert fetched is not None

        file_map, texts = build_map(fetched)
        with self.db.transaction() as c:
            # Two requests can race here. The unique pair (owner, repo) keeps one project.
            c.run(
                """INSERT INTO projects (owner_id, repo_url, commit_sha, file_map, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?)
                   ON CONFLICT (owner_id, repo_url) DO UPDATE SET
                   commit_sha = excluded.commit_sha, file_map = excluded.file_map,
                   updated_at = excluded.updated_at""",
                owner, repo.url, fetched.commit, dumps(file_map), now(), now(),
            )  # fmt: skip
            row = c.one("SELECT id FROM projects WHERE owner_id = ? AND repo_url = ?", owner, repo.url)
            assert row
            c.run("DELETE FROM project_files WHERE project_id = ?", row["id"])
            for rank, (path, content) in enumerate(texts.items()):
                c.insert("project_files", project_id=row["id"], path=path, rank=rank, content=content)
        self._save_live(owner, row["id"], live)
        return self.get(owner, row["id"])

    def _save_live(self, owner: str, project_id: int, live: dict) -> None:
        self.db.run(
            "UPDATE projects SET live_url = ?, live_text = ?, live_note = ? WHERE id = ? AND owner_id = ?",
            live["url"], live["text"], live["note"], project_id, owner,
        )  # fmt: skip

    def live_text(self, owner: str, project_id: int) -> str:
        row = self.db.one("SELECT live_text FROM projects WHERE id = ? AND owner_id = ?", project_id, owner)
        return row["live_text"] if row else ""

    def get(self, owner: str, project_id: int) -> dict:
        row = self.db.one("SELECT * FROM projects WHERE id = ? AND owner_id = ?", project_id, owner)
        if not row:
            raise NotFound("This project")
        return _view(row)

    def list(self, owner: str) -> list[dict]:
        rows = self.db.all("SELECT * FROM projects WHERE owner_id = ? ORDER BY updated_at DESC", owner)
        return [{k: v for k, v in _view(row).items() if k != "file_map"} for row in rows]

    def files(self, owner: str, project_id: int) -> dict[str, str]:
        """Masked text of the important files, most important first."""
        rows = self.db.all(
            """SELECT f.path, f.content FROM project_files f JOIN projects p ON p.id = f.project_id
               WHERE p.id = ? AND p.owner_id = ? ORDER BY f.rank""",
            project_id, owner,
        )  # fmt: skip
        return {row["path"]: row["content"] for row in rows}


def _view(row: dict) -> dict:
    return {
        "id": row["id"],
        "repo_url": row["repo_url"],
        "name": row["repo_url"].removeprefix("https://github.com/"),
        "commit_sha": row["commit_sha"],
        "live_url": row["live_url"],
        "live_note": row["live_note"],
        "file_map": json.loads(row["file_map"]),
        "updated_at": row["updated_at"],
    }
