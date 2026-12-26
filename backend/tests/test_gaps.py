import json

import pytest

from app.interview.generate import QuestionMaker
from app.interview.repeats import similarity
from app.interview.resume import find_code, parse_bullets
from app.interview.excerpts import cut
from app.interview.reword import plain_wording, relocate

from .helpers import CLEAR, GAP, PARTLY, answer, interview, start
from .repos import COMMIT_B, LARGE


@pytest.fixture
def project(client, github):
    github.files = dict(LARGE)
    return client.post("/api/projects", json={"repo_url": "https://github.com/demo/large"}).json()


def gaps(app, status=None):
    return app.state.gaps.search("local", None, status)


def answer_gap(client, project, text):
    """Run one interview and answer only the gap questions with `text`."""
    session = start(client, project)
    kinds = []
    for _ in range(10):
        current = client.get(f"/api/sessions/{session['id']}").json()["current"]
        kinds.append(current["kind"])
        answer(client, session["id"], text if current["kind"] == "gap" else CLEAR)
    assert "gap" in kinds
    return client.post(f"/api/reports/{session['id']}").json()


def test_a_gap_is_saved_with_its_topic_and_file(app, client, project):
    interview(client, project, {4: GAP, 5: PARTLY})
    [gap] = gaps(app)
    assert gap["times_missed"] == 1 and gap["status"] == "open"
    assert gap["source"]["path"].startswith("app/part") and gap["topic"]


def test_a_gap_comes_back_reworded(app, client, project):
    interview(client, project, {4: GAP})
    [gap] = gaps(app)
    session = start(client, project)
    row = app.state.db.one("SELECT * FROM questions WHERE session_id = ? AND kind = 'gap'", session["id"])
    assert row["gap_id"] == gap["id"]
    assert similarity(row["text"], gap["question"]) < 0.85
    assert json.loads(row["source_ref"])["path"] == gap["source"]["path"]


def test_two_clear_answers_in_different_interviews_fix_a_gap(app, client, project):
    interview(client, project, {4: GAP})
    first = answer_gap(client, project, CLEAR)
    assert gaps(app)[0]["clear_count"] == 1 and first["counts"]["compared"]["still_open"]
    second = answer_gap(client, project, CLEAR)
    assert gaps(app)[0]["status"] == "fixed"
    assert second["counts"]["compared"] == {
        "first": False, "fixed": [gaps(app)[0]["topic"]], "still_open": [], "new": []
    }  # fmt: skip
    session = start(client, project)  # a fixed gap is not asked again
    assert not app.state.db.all("SELECT 1 FROM questions WHERE session_id = ? AND kind = 'gap'", session["id"])


def test_a_miss_resets_clear_answers_and_partly_changes_nothing(app, client, project):
    interview(client, project, {4: GAP})
    answer_gap(client, project, CLEAR)
    answer_gap(client, project, PARTLY)
    assert gaps(app)[0]["clear_count"] == 1
    answer_gap(client, project, GAP)
    assert (gaps(app)[0]["clear_count"], gaps(app)[0]["times_missed"]) == (0, 2)
    assert gaps(app)[0]["keeps_coming_back"]


def test_walkthrough_gap_is_tracked_but_not_asked_twice(app, client, project):
    interview(client, project, {1: GAP})
    assert gaps(app)[0]["topic"] == "project walkthrough"
    session = start(client, project)
    kinds = app.state.db.all("SELECT kind FROM questions WHERE session_id = ?", session["id"])
    assert "gap" not in [k["kind"] for k in kinds]
    interview(client, project)
    interview(client, project)
    assert gaps(app)[0]["status"] == "fixed"


def test_at_most_three_gaps_come_back(app, client, project):
    interview(client, project, {i: GAP for i in range(4, 11)})
    session = start(client, project)
    kinds = [k["kind"] for k in app.state.db.all("SELECT kind FROM questions WHERE session_id = ?", session["id"])]
    assert kinds.count("gap") == 3 and len(kinds) == 10


def test_first_report_says_it_is_the_first(client, project):
    session_id, _ = interview(client, project, {4: GAP})
    compared = client.post(f"/api/reports/{session_id}").json()["counts"]["compared"]
    assert compared["first"] and len(compared["new"]) == 1 and compared["fixed"] == []


def test_gap_code_is_found_after_it_moves(app, client, github, project):
    interview(client, project, {4: GAP})
    [gap] = gaps(app)
    path = gap["source"]["path"]
    github.commit = COMMIT_B
    github.files[path] = "# new line\n# another\n" + github.files[path]
    client.post("/api/projects", json={"repo_url": project["repo_url"]})
    session = start(client, project)
    row = app.state.db.one("SELECT source_ref FROM questions WHERE session_id = ? AND kind = 'gap'", session["id"])
    source = json.loads(row["source_ref"])
    assert source["start"] == gap["source"]["start"] + 2 and source["snippet"] == gap["source"]["snippet"]


def test_gap_is_not_asked_when_its_code_is_deleted():
    maker = QuestionMaker(None, {"a.py": "x = 1\n"}, "u", "c", 1)
    assert relocate(maker, {"type": "code", "path": "gone.py", "snippet": "x"}) == (False, None)
    assert relocate(maker, {"type": "code", "path": "a.py", "snippet": "y = 2"}) == (False, None)
    assert relocate(maker, None) == (True, None)


def test_plain_wordings_change_each_time():
    earlier = []
    for _ in range(4):
        earlier.append(plain_wording("chunk size", earlier))
    assert len(set(earlier)) == 4


def test_gaps_belong_to_one_owner(app, client, project):
    interview(client, project, {4: GAP})
    assert app.state.gaps.search("other") == []
    assert app.state.gaps.earlier_wordings("other", gaps(app)[0]["id"]) == []


# Resume lines


def test_bullets_are_cleaned():
    text = "• Built a notes API with FastAPI\n\n  - Stored notes in SQLite  \n2) Cut costs by 40%\nshort\n– Wrote semantic search"
    assert parse_bullets(text) == [
        "Built a notes API with FastAPI", "Stored notes in SQLite", "Cut costs by 40%", "Wrote semantic search",
    ]  # fmt: skip
    assert len(parse_bullets("a long enough line\n" * 20)) == 8


def test_rare_words_decide_which_code_fits():
    pieces = cut("a.py", "def save(note):\n    return note\n") + cut("b.py", "def search(note):\n    return chroma.query(note)\n")
    assert find_code("Built note search with Chroma", pieces).path == "b.py"
    assert find_code("Led a Kubernetes rollout", pieces) is None


@pytest.fixture
def notes(client, github):
    from .repos import DEMO

    github.files = dict(DEMO)
    return client.post("/api/projects", json={"repo_url": "https://github.com/demo/notes"}).json()


RESUME = "- Built semantic search with chromadb collection\n- Deployed Kubernetes clusters serving 10000 people"


def test_resume_lines_are_checked_against_the_code(app, client, notes):
    session = start(client, notes, resume_text=RESUME)
    row = app.state.db.one("SELECT resume_checks FROM sessions WHERE id = ?", session["id"])
    supported, unsupported = json.loads(row["resume_checks"])
    assert supported["status"] == "found" and supported["source"]["path"] == "app/search.py"
    assert unsupported["status"] == "not_found"
    kinds = [q["kind"] for q in app.state.db.all("SELECT kind FROM questions WHERE session_id = ?", session["id"])]
    assert kinds.count("resume") == 1 and len(kinds) == 10


def test_report_lists_resume_lines_at_risk(app, client, notes):
    session = start(client, notes, resume_text=RESUME)
    for _ in range(10):
        current = client.get(f"/api/sessions/{session['id']}").json()["current"]
        answer(client, session["id"], GAP if current["kind"] == "resume" else CLEAR)
    report = client.post(f"/api/reports/{session['id']}").json()
    assert [r["problem"] for r in report["content"]["resume"]] == ["not_defended", "no_code"]
    assert report["content"]["resume"][0]["position"]
    assert report["counts"]["resume_checked"] == 2


def test_ai_cannot_invent_proof_for_a_resume_line(app, client, notes):
    provider = app.state.sessions.llm.provider
    provider._resume = lambda facts: {"items": [{
        "bullet_number": 1, "supported": True, "path": "ghost.py", "start_line": 1, "end_line": 5, "question": "How does it work here?",
        "area": "Code knowledge", "topic": "ghost", "expected_points": ["x"],
    }]}  # fmt: skip
    session = start(client, notes, resume_text=RESUME)
    checks = app.state.db.one("SELECT resume_checks FROM sessions WHERE id = ?", session["id"])["resume_checks"]
    assert [c["status"] for c in json.loads(checks)] == ["not_found", "not_found"]


def test_safer_wording_cannot_add_numbers(client, notes):
    from app.report.write import SaferWording, _safer

    risk = {"bullet": "Handled 500 requests per second", "problem": "no_code", "position": None}
    assert _safer([SaferWording(line_number=1, wording="Handled 900 requests.")], [risk])[0]["safer_wording"] is None
    assert _safer([SaferWording(line_number=1, wording="Tested with 500 requests.")], [risk])[0]["safer_wording"]
