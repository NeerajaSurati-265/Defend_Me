"""Database tables. Add a new migration to the end; never edit one that has shipped."""

MIGRATIONS: list[list[str]] = [
    [
        "CREATE TABLE owners (id TEXT PRIMARY KEY, name TEXT NOT NULL, created_at TEXT NOT NULL)",
        """INSERT INTO owners (id, name, created_at)
           VALUES ('local', 'Local owner', strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))""",
    ],
]
