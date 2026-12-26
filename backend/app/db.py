"""The only module that knows which database is used.

Everything else calls `one`, `all`, `run` or `transaction`, gets plain dicts back,
and never imports a database driver. Swapping the database means changing this file.
"""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .schema import MIGRATIONS

LOCAL_OWNER = "local"

DuplicateRow = sqlite3.IntegrityError


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def iso(seconds: float) -> str:
    return datetime.fromtimestamp(seconds, UTC).isoformat(timespec="seconds")


def dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


class Connection:
    def __init__(self, raw: sqlite3.Connection):
        self._raw = raw

    def one(self, sql: str, *params: Any) -> dict | None:
        row = self._raw.execute(sql, params).fetchone()
        return dict(row) if row else None

    def all(self, sql: str, *params: Any) -> list[dict]:
        return [dict(row) for row in self._raw.execute(sql, params).fetchall()]

    def run(self, sql: str, *params: Any) -> int:
        """Run a write and return how many rows it changed."""
        return self._raw.execute(sql, params).rowcount

    def insert(self, table: str, **values: Any) -> int:
        """Insert one row and return its id. Table and column names come from code, never input."""
        columns = ", ".join(values)
        marks = ", ".join("?" for _ in values)
        cursor = self._raw.execute(
            f"INSERT INTO {table} ({columns}) VALUES ({marks})", tuple(values.values())
        )
        return cursor.lastrowid or 0


class Database:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self._migrate()

    def _connect(self) -> sqlite3.Connection:
        raw = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        raw.row_factory = sqlite3.Row
        raw.execute("PRAGMA foreign_keys = ON")
        return raw

    @contextmanager
    def transaction(self) -> Iterator[Connection]:
        """All statements inside succeed together or not at all."""
        raw = self._connect()
        try:
            raw.execute("BEGIN IMMEDIATE")
            yield Connection(raw)
            raw.execute("COMMIT")
        except BaseException:
            if raw.in_transaction:
                raw.execute("ROLLBACK")
            raise
        finally:
            raw.close()

    @contextmanager
    def _read(self) -> Iterator[Connection]:
        raw = self._connect()
        try:
            yield Connection(raw)
        finally:
            raw.close()

    def one(self, sql: str, *params: Any) -> dict | None:
        with self._read() as c:
            return c.one(sql, *params)

    def all(self, sql: str, *params: Any) -> list[dict]:
        with self._read() as c:
            return c.all(sql, *params)

    def run(self, sql: str, *params: Any) -> int:
        with self.transaction() as c:
            return c.run(sql, *params)

    def insert(self, table: str, **values: Any) -> int:
        with self.transaction() as c:
            return c.insert(table, **values)

    def _migrate(self) -> None:
        with self.transaction() as c:
            c.run("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL)")
            row = c.one("SELECT MAX(version) AS version FROM schema_version")
            done = (row and row["version"]) or 0
            for number, statements in enumerate(MIGRATIONS, start=1):
                if number <= done:
                    continue
                for statement in statements:
                    c.run(statement)
                c.run("INSERT INTO schema_version (version) VALUES (?)", number)
