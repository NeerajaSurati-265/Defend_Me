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
    [
        # One row per AI request. Limits belong to the API key, so this has no owner.
        """CREATE TABLE llm_usage (
            id INTEGER PRIMARY KEY,
            session_id INTEGER,
            purpose TEXT NOT NULL,
            model TEXT NOT NULL,
            sent_at REAL NOT NULL,
            tokens INTEGER NOT NULL,
            prompt_tokens INTEGER NOT NULL,
            completion_tokens INTEGER NOT NULL,
            status TEXT NOT NULL
        )""",
        "CREATE INDEX llm_usage_time ON llm_usage (sent_at)",
    ],
    [
        """CREATE TABLE sessions (
            id INTEGER PRIMARY KEY,
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            role TEXT NOT NULL,
            level TEXT NOT NULL,
            resume_bullets TEXT NOT NULL DEFAULT '[]',
            commit_sha TEXT NOT NULL,
            status TEXT NOT NULL,
            error TEXT,
            retry_at TEXT,
            created_at TEXT NOT NULL,
            completed_at TEXT
        )""",
        "CREATE INDEX sessions_project ON sessions (project_id)",
        """CREATE TABLE questions (
            id INTEGER PRIMARY KEY,
            session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
            position INTEGER NOT NULL,
            kind TEXT NOT NULL,
            text TEXT NOT NULL,
            area TEXT NOT NULL,
            topic TEXT NOT NULL,
            source_ref TEXT NOT NULL,
            expected_points TEXT NOT NULL,
            UNIQUE (session_id, position)
        )""",
        """CREATE TABLE answers (
            id INTEGER PRIMARY KEY,
            question_id INTEGER NOT NULL UNIQUE REFERENCES questions(id) ON DELETE CASCADE,
            text TEXT NOT NULL,
            input_mode TEXT NOT NULL,
            status TEXT NOT NULL,
            verdict TEXT,
            reason TEXT,
            recommended_answer TEXT,
            clarity_notes TEXT,
            created_at TEXT NOT NULL,
            judged_at TEXT
        )""",
        # Verified questions that no interview has used yet.
        """CREATE TABLE question_pool (
            id INTEGER PRIMARY KEY,
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            commit_sha TEXT NOT NULL,
            role TEXT NOT NULL,
            level TEXT NOT NULL,
            question TEXT NOT NULL
        )""",
    ],
    [
        """CREATE TABLE reports (
            id INTEGER PRIMARY KEY,
            session_id INTEGER NOT NULL UNIQUE REFERENCES sessions(id) ON DELETE CASCADE,
            status TEXT NOT NULL,
            counts TEXT NOT NULL,
            content TEXT,
            created_at TEXT NOT NULL
        )""",
    ],
    [
        """CREATE TABLE gaps (
            id INTEGER PRIMARY KEY,
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            topic TEXT NOT NULL,
            area TEXT NOT NULL,
            source_ref TEXT NOT NULL,
            expected_points TEXT NOT NULL,
            question TEXT NOT NULL,
            times_missed INTEGER NOT NULL,
            clear_count INTEGER NOT NULL,
            last_asked TEXT NOT NULL,
            status TEXT NOT NULL
        )""",
        "CREATE INDEX gaps_project ON gaps (project_id)",
        # opened, missed, reopened, partly, clear, fixed
        """CREATE TABLE gap_events (
            id INTEGER PRIMARY KEY,
            gap_id INTEGER NOT NULL REFERENCES gaps(id) ON DELETE CASCADE,
            session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
            question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
            event TEXT NOT NULL,
            created_at TEXT NOT NULL
        )""",
        "CREATE INDEX gap_events_gap ON gap_events (gap_id)",
        "ALTER TABLE questions ADD COLUMN gap_id INTEGER REFERENCES gaps(id)",
        "ALTER TABLE sessions ADD COLUMN resume_checks TEXT NOT NULL DEFAULT '[]'",
    ],
    [
        """CREATE TABLE daily_questions (
            owner_id TEXT NOT NULL REFERENCES owners(id),
            date TEXT NOT NULL,
            role TEXT NOT NULL,
            question TEXT NOT NULL,
            answer_text TEXT,
            created_at TEXT NOT NULL,
            answered_at TEXT,
            PRIMARY KEY (owner_id, date)
        )""",
        """CREATE TABLE growth_targets (
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            role TEXT NOT NULL,
            level TEXT NOT NULL,
            target INTEGER NOT NULL,
            PRIMARY KEY (project_id, role, level)
        )""",
    ],
    [
        # High level only: up to 2 follow-ups that belong to one question.
        """CREATE TABLE follow_ups (
            id INTEGER PRIMARY KEY,
            question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
            position INTEGER NOT NULL,
            text TEXT NOT NULL,
            answer_text TEXT,
            input_mode TEXT,
            created_at TEXT NOT NULL,
            UNIQUE (question_id, position)
        )""",
    ],
    [
        "ALTER TABLE projects ADD COLUMN live_text TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE projects ADD COLUMN live_note TEXT",
        # Public docs pages, the same for every owner.
        """CREATE TABLE docs_pages (
            url TEXT PRIMARY KEY,
            library TEXT NOT NULL,
            title TEXT NOT NULL,
            text TEXT NOT NULL,
            fetched_at TEXT NOT NULL
        )""",
    ],
]
