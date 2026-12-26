"""Database tables. Add a new migration to the end; never edit one that has shipped."""

MIGRATIONS: list[list[str]] = [
    [
        "CREATE TABLE owners (id TEXT PRIMARY KEY, name TEXT NOT NULL, created_at TEXT NOT NULL)",
        """INSERT INTO owners (id, name, created_at)
           VALUES ('local', 'Local owner', strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))""",
    ],
    [
        """CREATE TABLE projects (
            id INTEGER PRIMARY KEY,
            owner_id TEXT NOT NULL REFERENCES owners(id),
            repo_url TEXT NOT NULL,
            live_url TEXT,
            commit_sha TEXT NOT NULL,
            file_map TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE (owner_id, repo_url)
        )""",
        # Masked text of the important files, so questions can be checked against real lines.
        """CREATE TABLE project_files (
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            path TEXT NOT NULL,
            rank INTEGER NOT NULL,
            content TEXT NOT NULL,
            PRIMARY KEY (project_id, path)
        )""",
    ],
]
