from app.db import iso
from app.interview.follow_ups import usable_follow_up
from app.llm.base import LimitReached

from .helpers import CLEAR, GAP, PARTLY, answer, interview, start

SHORT = "It stays apart from the web."


def reply(client, result, text, **extra):
    body = {"follow_up_id": result["follow_ups"][-1]["id"], "text": text, **extra}
    return client.post(f"/api/sessions/questions/{result['question_id']}/follow-up", json=body)


def test_vague_answer_gets_a_follow_up_without_feedback(client, project):
    session = start(client, project, level="high")
    result = answer(client, session["id"], PARTLY)
    assert result["status"] == "follow_up" and len(result["follow_ups"]) == 1
    # Feedback would give away what is missing.
    assert result["verdict"] is result["reason"] is result["recommended_answer"] is result["source"] is None
    now = client.get(f"/api/sessions/{session['id']}").json()
    assert now["current"]["position"] == 1 and now["current"]["follow_ups"][0]["text"] == result["follow_ups"][0]["text"]
    assert now["verdicts"] == []

    done = reply(client, result, CLEAR).json()
    assert done["status"] == "judged" and done["verdict"] == "Clear"
    assert done["follow_ups"][0]["answer_text"] == CLEAR
    assert client.get(f"/api/sessions/{session['id']}").json()["current"]["position"] == 2


def test_at_most_two_follow_ups(client, project):
    session = start(client, project, level="high")
    first = answer(client, session["id"], SHORT)
    second = reply(client, first, "It is apart too.").json()
    assert second["status"] == "follow_up" and len(second["follow_ups"]) == 2
    last = reply(client, second, "Yes.").json()
    assert last["status"] == "judged" and last["verdict"] == "Partly clear" and len(last["follow_ups"]) == 2


def test_no_follow_up_for_clear_gap_or_lower_levels(client, project):
    high = start(client, project, level="high")
    assert answer(client, high["id"], CLEAR)["status"] == "judged"
    assert answer(client, high["id"], GAP)["status"] == "judged"
    medium = start(client, project, level="medium")
    assert answer(client, medium["id"], PARTLY)["status"] == "judged"


def test_an_interview_with_follow_ups_still_has_10_results(client, project):
    session = start(client, project, level="high")
    for _ in range(10):
        result = answer(client, session["id"], PARTLY)
        while result["status"] == "follow_up":
            result = reply(client, result, CLEAR).json()
    report = client.post(f"/api/reports/{session['id']}").json()
    assert report["counts"]["all"]["total"] == 10 and len(report["answers"]) == 10
    assert report["answers"][0]["follow_ups"][0]["answer_text"] == CLEAR


def test_double_click_keeps_the_first_reply(app, client, project):
    session = start(client, project, level="high")
    result = answer(client, session["id"], PARTLY)
    reply(client, result, CLEAR)
    again = reply(client, result, "Something else").json()
    assert again["follow_ups"][0]["answer_text"] == CLEAR and again["status"] == "judged"


def test_reply_is_saved_when_the_limit_is_reached(app, client, project, monkeypatch):
    session = start(client, project, level="high")
    result = answer(client, session["id"], PARTLY)
    llm = app.state.answers.llm

    def limited(*args):
        raise LimitReached(2_000_000_000)

    with monkeypatch.context() as patch:
        patch.setattr(llm, "ask", limited)
        waiting = reply(client, result, CLEAR).json()
        assert waiting["status"] == "pending" and waiting["retry_at"] == iso(2_000_000_000)
    done = client.post(f"/api/sessions/questions/{result['question_id']}/judge").json()
    assert done["verdict"] == "Clear"


def test_follow_ups_belong_to_one_owner_and_one_question(client, other_client, project):
    session = start(client, project, level="high")
    result = answer(client, session["id"], PARTLY)
    assert reply(other_client, result, CLEAR).status_code == 404
    wrong = {"follow_up_id": 999, "text": CLEAR}
    assert client.post(f"/api/sessions/questions/{result['question_id']}/follow-up", json=wrong).status_code == 404
    assert reply(client, result, "  ").status_code == 400


def test_a_repeated_follow_up_is_not_asked():
    earlier = [{"text": "What happens when the write fails?"}]
    assert not usable_follow_up("What happens when the write fails?", "Why SQLite?", earlier)
    assert not usable_follow_up("Why SQLite?", "Why SQLite?", [])
    assert not usable_follow_up("", "Why SQLite?", [])
    assert usable_follow_up("How would you notice a failed write?", "Why SQLite?", earlier)


def test_answered_follow_ups_are_not_asked_again(app, client, project):
    session = start(client, project, level="high")
    result = answer(client, session["id"], PARTLY)
    reply(client, result, CLEAR)
    texts = [row["text"] for row in app.state.sessions.answered("local", project["id"])]
    assert result["follow_ups"][0]["text"] in texts
