import json
from collections import Counter
from datetime import UTC, datetime, timedelta

from app.memory.daily import QUESTIONS_FILE, DailyService

from .helpers import GAP, interview

TODAY = datetime.now(UTC).date().isoformat()


def test_sixty_draft_questions():
    questions = json.loads(QUESTIONS_FILE.read_text())
    assert Counter(q["role"] for q in questions) == {"ai": 15, "backend": 15, "devops": 15, "fullstack": 15}
    assert len({q["id"] for q in questions}) == len({q["question"] for q in questions}) == 60
    assert all(isinstance(q["reviewed"], bool) and q["explanation"] for q in questions)


def test_same_question_all_day_and_explanation_after_answering(client):
    first = client.get(f"/api/daily/{TODAY}").json()
    assert client.get(f"/api/daily/{TODAY}").json() == first
    assert first["kind"] == "general" and first["reviewed"] is False
    assert "explanation" not in first
    done = client.post(f"/api/daily/{TODAY}", json={"text": "I would check retrieval."}).json()
    assert done["explanation"] and done["answer_text"] == "I would check retrieval."
    again = client.post(f"/api/daily/{TODAY}", json={"text": "Something else"}).json()
    assert again["answer_text"] == "I would check retrieval."  # the first answer counts


def test_empty_answer_and_wrong_dates_are_refused(client):
    client.get(f"/api/daily/{TODAY}")
    assert client.post(f"/api/daily/{TODAY}", json={"text": "  "}).status_code == 400
    assert client.get("/api/daily/2020-01-01").status_code == 400
    assert client.get("/api/daily/tomorrow").status_code == 400


def test_an_open_gap_comes_first(client, project):
    interview(client, project, {4: GAP})
    daily = client.get(f"/api/daily/{TODAY}").json()
    assert daily["kind"] == "gap" and "source" not in daily and "points" not in daily
    done = client.post(f"/api/daily/{TODAY}", json={"text": "Because"}).json()
    assert done["source"]["path"] and done["points"]


def test_questions_rotate(app, client, project):
    interview(client, project, {4: GAP}, role="devops")
    service = DailyService(app.state.db, app.state.gaps)
    kinds, ids = [], []
    for i in range(4):
        row = service._from_gap("local", "") or service._general("local", service._role("local"))
        day = (datetime.now(UTC).date() + timedelta(days=i)).isoformat()
        app.state.db.insert("daily_questions", owner_id="local", date=day, role="devops", question=json.dumps(row), created_at="")
        kinds.append(row["kind"])
        ids.append(row["id"])
    assert kinds == ["gap", "general", "gap", "general"]
    assert ids[1] != ids[3] and ids[1].startswith("devops")


def test_reviewed_questions_come_first(app):
    base = {"role": "ai", "area": "Code knowledge", "question": "Q?", "explanation": "E"}
    questions = [base | {"id": "a", "reviewed": False}, base | {"id": "b", "reviewed": True}]
    assert DailyService(app.state.db, app.state.gaps, questions)._general("local", "ai")["id"] == "b"


def test_daily_question_costs_no_ai_call(app, client):
    client.get(f"/api/daily/{TODAY}")
    client.post(f"/api/daily/{TODAY}", json={"text": "x"})
    assert app.state.db.all("SELECT * FROM llm_usage") == []


def test_daily_answers_belong_to_one_owner(client, other_client):
    client.get(f"/api/daily/{TODAY}")
    client.post(f"/api/daily/{TODAY}", json={"text": "mine"})
    assert other_client.get(f"/api/daily/{TODAY}").json()["answered"] is False
