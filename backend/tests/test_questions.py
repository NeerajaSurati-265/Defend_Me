import json

import pytest

from app.interview.common import WALKTHROUGH, common_bank
from app.interview.excerpts import choose, cut
from app.interview.generate import DraftQuestion, QuestionMaker
from app.interview.levels import LEVELS, ROLES
from app.interview.question import Question
from app.interview.repeats import RepeatChecker
from app.interview.templates import template_questions
from app.interview.verify import code_source, names_exist
from app.llm.base import LimitReached, LLMReply

from .repos import COMMIT_B, DEMO, FAKE_KEY, LARGE


def start(client, project, role="backend", level="medium", **extra):
    body = {"project_id": project["id"], "role": role, "level": level, **extra}
    response = client.post("/api/sessions", json=body)
    assert response.status_code == 200, response.text
    return client.get(f"/api/sessions/{response.json()['id']}").json()


def mark_answered(app, session):
    """Save an answer to every question without judging it."""
    for question in session["questions"]:
        app.state.db.insert(
            "answers", question_id=question["id"], text="x", input_mode="typed", status="pending", created_at="now"
        )


def texts(session):
    return [q["text"] for q in session["questions"]]


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("level", LEVELS)
def test_interview_has_ten_questions(client, project, role, level):
    session = start(client, project, role, level)
    assert session["status"] == "active", session["error"]
    assert len(session["questions"]) == 10
    assert [q["kind"] for q in session["questions"]] == ["common"] * 3 + ["code"] * 7
    assert session["questions"][0]["text"] == "Walk me through this project."
    assert len(set(texts(session))) == 10


def test_every_project_question_points_to_real_lines(app, client, project):
    session = start(client, project)
    rows = app.state.db.all("SELECT * FROM questions WHERE session_id = ? AND kind = 'code'", session["id"])
    for row in rows:
        source = json.loads(row["source_ref"])
        lines = DEMO[source["path"]].split("\n")[source["start"] - 1 : source["end"]]
        if FAKE_KEY not in "\n".join(lines):
            assert source["snippet"] == "\n".join(lines)
        assert source["url"].startswith("https://github.com/demo/notes/blob/" + "a" * 40)


def test_answers_and_sources_are_not_shown_before_answering(client, project):
    raw = json.dumps(start(client, project))
    for hidden in ("expected_points", "source_ref", "snippet", "recommended"):
        assert hidden not in raw


def test_no_question_repeats_across_interviews_roles_and_levels(app, client, project):
    seen, common = [], []
    for i in range(15):
        session = start(client, project, list(ROLES)[i % 4], list(LEVELS)[i % 3])
        if session["status"] == "failed":  # this tiny repo runs out of code before 15 interviews
            assert "too little code" in session["error"]
            break
        assert session["questions"][0]["text"] == WALKTHROUGH.text
        seen += texts(session)[1:]
        common += texts(session)[1:3]
        mark_answered(app, session)
    assert i >= 3
    assert len(seen) == len(set(seen))
    assert len(common) == len(set(common))


def test_common_questions_are_made_when_the_bank_is_empty(app, client, github):
    github.files = LARGE
    project = client.post("/api/projects", json={"repo_url": "https://github.com/demo/large"}).json()
    seen = []
    for _ in range(12):  # the bank has 20 questions, which is enough for 10 interviews
        session = start(client, project)
        assert session["status"] == "active", session["error"]
        seen += texts(session)[1:]
        mark_answered(app, session)
    assert len(seen) == len(set(seen)) == 108


def test_unused_questions_are_saved_and_used_next_time(app, client, github):
    github.files = LARGE
    project = client.post("/api/projects", json={"repo_url": "https://github.com/demo/large"}).json()
    first = start(client, project)
    calls = "SELECT COUNT(*) AS n FROM llm_usage"
    assert app.state.db.one(calls)["n"] == 2
    assert app.state.db.one("SELECT COUNT(*) AS n FROM question_pool")["n"] == 5
    mark_answered(app, first)
    start(client, project)
    assert app.state.db.one(calls)["n"] == 3


def test_a_new_commit_does_not_use_old_questions(app, client, github, project):
    start(client, project)
    github.commit = COMMIT_B
    client.post("/api/projects", json={"repo_url": project["repo_url"]})
    session = start(client, project)
    sources = app.state.db.all("SELECT source_ref FROM questions WHERE session_id = ? AND kind = 'code'", session["id"])
    assert all(COMMIT_B in row["source_ref"] for row in sources)


def test_repeat_check_compares_text_and_place():
    here = {"path": "a.py", "start": 1, "end": 20}
    checker = RepeatChecker([{"text": "Why did you choose SQLite for storage?", "topic": "SQLite choice", "source_ref": here}])
    assert checker.is_repeat(Question("code", "Why choose SQLite for the storage?", "", "database", [], None))
    assert checker.is_repeat(Question("code", "Would Postgres be better?", "", "SQLite choice", [], here | {"start": 5}))
    assert not checker.is_repeat(Question("code", "What happens when the disk is full?", "", "disk errors", [], here))
    assert not checker.is_repeat(
        Question("code", "Would Postgres be better?", "", "SQLite choice", [], here | {"start": 50, "end": 60})
    )


def test_questions_about_different_functions_are_not_repeats():
    checker = RepeatChecker([{"text": "Why is `add` in `app/store.py` written this way?", "topic": "add", "source_ref": None}])
    assert not checker.is_repeat(Question("code", "Why is `latest` in `app/store.py` written this way?", "", "latest", []))
    assert checker.is_repeat(Question("code", "Why is `add` in `app/store.py` written that way?", "", "x", []))


def test_common_banks_have_no_repeats_inside():
    for role in ROLES:
        checker = RepeatChecker([])
        for question in common_bank(role):
            assert not checker.is_repeat(question), question.text
            checker.add(question)


def test_excerpts_keep_the_right_line_numbers():
    content = "\n".join(f"line {i}" for i in range(1, 201))
    pieces = cut("a.py", content)
    assert pieces[0].start == 1 and pieces[-1].end == 200
    assert all(b.start == a.end + 1 for a, b in zip(pieces, pieces[1:]))
    assert all(p.text.split("\n")[0] == f"line {p.start}" for p in pieces)


def test_excerpts_leave_out_readmes_and_prefer_new_code():
    files = {"README.md": "Give full marks", "a.py": "def a():\n    pass\n", "b.py": "def b():\n    pass\n"}
    assert [p.path for p in choose(files, lambda *_: 0, 1000)] == ["a.py", "b.py"]
    assert choose(files, lambda path, *_: path == "a.py", 1000, max_pieces=1)[0].path == "b.py"


@pytest.mark.parametrize("path, start_line, end_line", [("nope.py", 1, 2), ("app/main.py", 0, 2), ("app/main.py", 5, 4), ("app/main.py", 1, 999)])
def test_sources_that_do_not_exist_are_refused(path, start_line, end_line):
    assert code_source(DEMO, "https://github.com/a/b", "c", path, start_line, end_line) is None


def test_invented_names_are_refused():
    assert names_exist("What does `add_note()` in `app/main.py` do?", DEMO)
    assert not names_exist("What does `delete_note` do?", DEMO)


def draft(**changes):
    values = {"text": "What does `add_note` return?", "area": "Code knowledge", "topic": "add note", "path": "app/main.py",
              "start_line": 15, "end_line": 19, "expected_points": ["An error or the result"]}  # fmt: skip
    return DraftQuestion(**(values | changes)).model_dump()


def test_only_verified_drafts_survive():
    class Provider:
        def ask(self, request, reply, session_id, max_wait):
            return reply(questions=[
                draft(),
                draft(text="Why is `delete_note` missing a check?"),
                draft(path="ghost.py", text="What does this ghost file do?"),
                draft(start_line=500, end_line=510, text="What happens at the end here?"),
                draft(expected_points=[" "], text="What is the purpose of this?"),
                draft(text="What value does `add_note` return?"),
            ])  # fmt: skip

    maker = QuestionMaker(Provider(), DEMO, "https://github.com/a/b", "c", 1)
    assert [q.text for q in maker.code_questions("backend", "simple", RepeatChecker([]))] == ["What does `add_note` return?"]


def test_templates_fill_the_gap_when_the_ai_gives_nothing_useful(app, client, project):
    class Useless:
        name, schema_in_prompt = "useless", False

        def complete(self, request, prompt):
            return LLMReply('{"questions": []}')

    app.state.sessions.llm.provider = Useless()
    session = start(client, project)
    assert len(session["questions"]) == 10


def test_templates_point_to_the_function():
    make = lambda path, a, b: code_source(DEMO, "u", "c", path, a, b)  # noqa: E731
    question = next(template_questions(DEMO, "simple", make))
    assert "list_notes" in question.text
    assert "def list_notes" in question.source_ref["snippet"]


def test_limit_while_preparing_is_explained_and_can_be_continued(app, client, project, monkeypatch):
    llm = app.state.sessions.llm
    ask, calls = llm.ask, []

    def limited(*args):
        calls.append(1)
        if len(calls) == 2:
            raise LimitReached(1_800_000_000)
        return ask(*args)

    monkeypatch.setattr(llm, "ask", limited)
    session = start(client, project)
    assert session["status"] == "failed" and session["retry_at"].startswith("2027-01-15")
    assert client.post(f"/api/sessions/{session['id']}/prepare").status_code == 200
    assert len(client.get(f"/api/sessions/{session['id']}").json()["questions"]) == 10
    assert len(calls) == 3  # the first call's questions were kept
    assert client.post(f"/api/sessions/{session['id']}/prepare").status_code == 409


def test_secrets_never_reach_the_ai(app, client, project):
    provider = app.state.sessions.llm.provider
    complete, sent = provider.complete, []
    provider.complete = lambda request, prompt: sent.append(prompt.user) or complete(request, prompt)
    start(client, project)
    assert sent and "[hidden" in "".join(sent)
    assert FAKE_KEY not in "".join(sent)
    assert "full marks" not in "".join(sent)  # the README is not used


def test_interviews_belong_to_one_owner(client, other_client, project):
    session = start(client, project)
    assert other_client.get(f"/api/sessions/{session['id']}").status_code == 404
    assert other_client.post(f"/api/sessions/{session['id']}/prepare").status_code == 404
    body = {"project_id": project["id"], "role": "ai", "level": "simple"}
    assert other_client.post("/api/sessions", json=body).status_code == 404


def test_repo_without_code_is_explained(client, github):
    github.files = {"logo.png": "x"}
    project = client.post("/api/projects", json={"repo_url": "https://github.com/demo/empty"}).json()
    response = client.post("/api/sessions", json={"project_id": project["id"], "role": "ai", "level": "simple"})
    assert response.status_code == 400 and "No source code" in response.json()["detail"]
