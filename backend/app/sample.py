"""Example interviews for looking at the screens. Used only with SAMPLE_DATA=1, in a database of its own."""

from datetime import UTC, datetime, timedelta

from .db import LOCAL_OWNER, Database
from .repo.fetch import FetchedRepo

SAMPLE_URL = "https://github.com/defend-it-sample/notes-app"

_FILES = {
    "requirements.txt": "fastapi\nchromadb\npytest\n",
    "app/main.py": '''from fastapi import FastAPI

from .search import search
from .store import NoteStore

app = FastAPI()
store = NoteStore()


@app.get("/notes")
def list_notes(limit: int = 20):
    return store.latest(limit)


@app.post("/notes")
def add_note(text: str):
    if len(text) > 500:
        return {"error": "too long"}
    return store.add(text)


@app.get("/search")
def search_notes(query: str):
    return search(store.index, query)
''',
    "app/store.py": '''import sqlite3


class NoteStore:
    def __init__(self, path="notes.db"):
        self.db = sqlite3.connect(path)

    def add(self, text):
        self.db.execute("INSERT INTO notes (text) VALUES (?)", (text,))
        self.db.commit()
        return {"ok": True}

    def latest(self, limit):
        rows = self.db.execute("SELECT text FROM notes ORDER BY id DESC LIMIT ?", (limit,))
        return [row[0] for row in rows]
''',
    "app/search.py": '''import chromadb


def build_index(notes):
    client = chromadb.Client()
    collection = client.create_collection("notes")
    collection.add(documents=notes, ids=[str(i) for i in range(len(notes))])
    return collection


def search(collection, query, top_k=5):
    result = collection.query(query_texts=[query], n_results=top_k)
    return result["documents"][0]


def chunk(text, size=800, overlap=100):
    parts = []
    start = 0
    while start < len(text):
        parts.append(text[start:start + size])
        start += size - overlap
    return parts


def rank(results, boost=1.2):
    return sorted(results, key=lambda item: item["score"] * boost, reverse=True)


def highlight(text, query):
    return text.replace(query, f"<mark>{query}</mark>")
''',
}

_CLEAR = (
    "Sample answer: the search code is separate from the web code, so I can test it alone and change the "
    "library later without touching the routes."
)
_PARTLY = "Sample answer: it keeps the search code apart from the rest."
_GAP = "Sample answer: I don't know."
_WALKS = [
    "Sample answer: it is a notes app with search.",
    "Sample answer: it stores notes and finds them again. The API takes a note, saves it in SQLite, and Chroma "
    "searches by meaning.",
    "Sample answer: this app helps students find old notes by meaning, not only by exact words. A note goes "
    "through the API into SQLite, and a copy goes into Chroma. A search compares the question with every note and "
    "returns the closest five. I built all of it, and the main decision was to keep SQLite as the one true copy.",
]
_MISSED = [{2: _GAP, 4: _GAP, 6: _GAP, 7: _PARTLY, 9: _GAP}, {3: _PARTLY, 5: _GAP, 8: _PARTLY}, {6: _PARTLY, 9: _GAP}]
_RESUME = "Built semantic search with chromadb\nServed 10000 daily users with Kubernetes"


def fill_with_samples(db: Database, projects, sessions, answers, reports) -> None:
    if db.one("SELECT 1 AS yes FROM projects LIMIT 1"):
        return
    real_fetch = projects.fetch
    projects.fetch = lambda repo, known: FetchedRepo("5a" * 20, {p: t.encode() for p, t in _FILES.items()})
    try:
        project = projects.open(LOCAL_OWNER, SAMPLE_URL)
    finally:
        projects.fetch = real_fetch
    for number, missed in enumerate(_MISSED):
        session_id = sessions.create(LOCAL_OWNER, project["id"], "ai", "simple", _RESUME)
        sessions.prepare(LOCAL_OWNER, session_id)
        for position in range(1, 11):
            question = sessions.view(LOCAL_OWNER, session_id)["current"]
            text = _WALKS[number] if position == 1 else missed.get(position, _CLEAR)
            answers.submit(LOCAL_OWNER, question["id"], text, "typed")
        reports.create(LOCAL_OWNER, session_id)
        day = (datetime.now(UTC) - timedelta(days=9 - 3 * number)).isoformat(timespec="milliseconds")
        db.run("UPDATE sessions SET created_at = ?, completed_at = ? WHERE id = ?", day, day, session_id)
