import json
from pathlib import Path
from urllib.parse import urlsplit

from app.docs_source import libraries, questions
from app.docs_source.libraries import code_using, detect
from app.live.fetch import Page
from app.live.page import PageReader  # noqa: F401  (the shape FakeWeb follows)

from .helpers import CLEAR, answer, interview, start
from .repos import DEMO

CHROMA = "https://docs.trychroma.com/docs/collections/configure"
FASTAPI = "https://fastapi.tiangolo.com/async/"
TEXT = "\n".join([
    "Menu", "Home", "Search",
    *["Something about the weather that has nothing to do with this at all."] * 20,
    "A collection query compares the query texts with all documents and returns the closest results.",
    "The index can use cosine distance or squared distance, and the choice changes which documents come first.",
    *["More about the weather, which still has nothing to do with this page."] * 20,
])  # fmt: skip


def with_docs(web, *urls):
    for url in urls:
        web.pages[url] = Page(url, "Docs page", TEXT)


def docs_of(app, session_id):
    return [json.loads(r["source_ref"]) for r in app.state.db.all(
        "SELECT source_ref FROM questions WHERE kind = 'docs' AND session_id = ?", session_id)]  # fmt: skip


def test_every_site_on_the_list_is_https_and_complete():
    sites = json.loads((Path(libraries.__file__).parents[1] / "data" / "docs_sites.json").read_text())
    for site in sites:
        assert site["library"] and site["packages"] and site["pages"]
        assert all(urlsplit(page).scheme == "https" for page in site["pages"])


def test_libraries_are_found_in_every_kind_of_file():
    files = {
        "requirements.txt": "FastAPI[all]>=0.1\n# comment\nscikit_learn\nmy-own-lib\n-r other.txt\n",
        "web/package.json": '{"dependencies": {"react": "19"}, "devDependencies": {"@tanstack/react-query": "5"}}',
        "pyproject.toml": '[project]\ndependencies = ["redis>=5"]\n[tool.poetry.dependencies]\nflask = "*"\n',
        "broken/package.json": "{not json",
    }
    assert [lib.name for lib in detect(files)] == ["FastAPI", "scikit-learn", "React", "TanStack Query", "Redis", "Flask"]


def test_code_that_uses_a_library_is_found():
    chroma = next(lib for lib in detect(DEMO) if lib.name == "Chroma")
    assert code_using(DEMO, chroma).path == "app/search.py"
    react = libraries._BY_PACKAGE["react"]
    files = {"src/App.jsx": 'import { useState } from "react";\n\nexport const App = () => useState(1);\n'}
    assert code_using(files, react).path == "src/App.jsx"
    assert code_using({"src/a.js": 'import x from "react-dom";\n'}, react) is None


def test_the_part_closest_to_the_code_is_chosen():
    part = questions.closest_part(TEXT, DEMO["app/search.py"])
    assert "collection query compares" in part


def test_high_interview_has_two_docs_questions(app, client, project, web):
    with_docs(web, CHROMA, FASTAPI)
    session = start(client, project, level="high")
    sources = docs_of(app, session["id"])
    assert len(sources) == 2 and {s["docs"]["url"] for s in sources} == {CHROMA, FASTAPI}
    for source in sources:
        assert source["docs"]["quote"] in TEXT and source["snippet"] in DEMO[source["path"]]
    # Only the listed host may answer.
    assert all(host == urlsplit(url).hostname for url, host in web.asked)


def test_no_docs_questions_below_high(app, client, project, web):
    with_docs(web, CHROMA, FASTAPI)
    for level in ("simple", "medium"):
        assert docs_of(app, start(client, project, level=level)["id"]) == []
    assert web.asked == []


def test_pages_that_can_not_be_read_are_skipped(app, client, project):
    session = start(client, project, level="high")
    assert session["status"] == "active" and session["total"] == 10 and docs_of(app, session["id"]) == []


def test_docs_are_cached(app, client, project, web):
    with_docs(web, CHROMA, FASTAPI)
    start(client, project, level="high")
    first = len(web.asked)
    web.pages.clear()
    assert len(docs_of(app, start(client, project, level="high")["id"])) == 2
    assert len(web.asked) == first


def test_the_docs_link_appears_only_after_the_answer(client, project, web):
    with_docs(web, CHROMA, FASTAPI)
    session = start(client, project, level="high")
    for _ in range(10):
        current = client.get(f"/api/sessions/{session['id']}").json()["current"]
        assert "source" not in current and "trychroma" not in json.dumps(current)
        result = answer(client, session["id"], CLEAR)
        if result["kind"] == "docs":
            assert result["source"]["docs"]["url"] in (CHROMA, FASTAPI)
            return
    raise AssertionError("no docs question was asked")


def test_invented_docs_and_code_are_thrown_away(app, client, project, web):
    with_docs(web, CHROMA, FASTAPI)
    provider = app.state.sessions.llm.provider
    real = provider._docs

    def lie(facts):
        reply = real(facts)
        reply["questions"][0]["docs_quote"] = "The docs promise that this index is always ten times faster"
        reply["questions"][1]["start_line"] = reply["questions"][1]["end_line"] = 9_999
        return reply

    provider._docs = lie
    session = start(client, project, level="high")
    assert session["status"] == "active" and docs_of(app, session["id"]) == []


def test_answered_docs_questions_do_not_return(app, client, project, github, web):
    with_docs(web, CHROMA, FASTAPI)
    first, _ = interview(client, project, level="high")
    asked = {r["text"] for r in app.state.db.all("SELECT text FROM questions WHERE kind = 'docs' AND session_id = ?", first)}
    second = start(client, project, level="high")
    if second["status"] == "active":
        again = {r["text"] for r in app.state.db.all("SELECT text FROM questions WHERE session_id = ?", second["id"])}
        assert not asked & again
