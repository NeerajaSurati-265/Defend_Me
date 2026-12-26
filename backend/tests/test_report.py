import pytest

from app.llm.base import LimitReached
from app.report.counts import count_results
from app.report.write import DidWell, Improve, ReportText, check_report, honest, is_quote

from .helpers import CLEAR, GAP, PARTLY, interview, start


def made(position, verdict, text="I used SQLite because it needs no server to run.", area="Code knowledge"):
    return {"position": position, "verdict": verdict, "text": text, "area": area, "question": f"Question {position}?",
            "reason": f"Reason {position}.", "clarity": None}  # fmt: skip


def test_counts():
    counts = count_results([
        made(1, "Clear"), made(2, "Gap"), made(3, "Partly clear"), made(4, "Clear", area="Problem solving"),
    ])  # fmt: skip
    assert counts["all"] == {"clear": 2, "partly": 1, "gap": 1, "total": 4}
    areas = {a["area"]: a for a in counts["areas"]}
    assert areas["Code knowledge"]["clear"] == 1 and areas["Code knowledge"]["total"] == 3
    assert areas["Design decisions"]["total"] == 0


def reply(**changes):
    return ReportText(**({"summary": "Good start.", "did_well": [], "improve": [], "safer_wordings": [], "english_habit": "", "next_step": "Read store.py."} | changes))


def test_quotes_must_be_real():
    text = "I used SQLite because it needs no server to run."
    assert is_quote('"used SQLite, because it needs"', text)
    assert not is_quote("used Postgres because it needs", text)
    assert not is_quote("I used", text)
    points = [
        DidWell(question_number=1, quote="it needs no server", point="Good reason."),
        DidWell(question_number=1, quote="I used SQLite because", point="Same answer again."),
        DidWell(question_number=2, quote="something never said here", point="Invented."),
        DidWell(question_number=9, quote="it needs no server", point="No such question."),
        DidWell(question_number=3, quote="it needs no server", point="This was a gap."),
    ]
    report = check_report(reply(did_well=points), [made(1, "Clear"), made(2, "Clear"), made(3, "Gap")])
    assert [p["position"] for p in report["did_well"]] == [1]


def improve(number):
    return Improve(question_number=number, what_went_wrong="Vague.", why_it_matters="It matters.", practice_question="Why?")


def test_criticism_must_match_an_answer_that_was_not_clear():
    answers = [made(1, "Clear"), made(2, "Partly clear"), made(3, "Gap")]
    report = check_report(reply(improve=[improve(1), improve(2), improve(42)]), answers)
    assert [p["position"] for p in report["improve"]] == [3, 2]  # the gap was missing, so plain code added it
    assert report["improve"][0]["what_went_wrong"] == "Reason 3."


def test_at_most_three_improvements_and_none_when_all_clear():
    assert len(check_report(reply(improve=[]), [made(i, "Gap") for i in range(1, 8)])["improve"]) == 3
    assert check_report(reply(improve=[improve(1)]), [made(1, "Clear")])["improve"] == []


@pytest.mark.parametrize(
    "bad",
    ["You are 80% ready.", "You are about 70 percent there.", "You will get the job.", "You would pass the interview.",
     "You will be hired soon.", "You could land this internship."],
)  # fmt: skip
def test_no_percentages_or_job_predictions(bad):
    assert honest(f"You explain storage well. {bad}") == "You explain storage well."


def test_summary_falls_back_to_plain_counts():
    report = check_report(reply(summary="You are 90% ready."), [made(1, "Clear"), made(2, "Gap")])
    assert "1 of 2" in report["summary"]


def test_report_after_an_interview(client, project):
    session_id, _ = interview(client, project, {2: GAP, 5: PARTLY})
    assert client.get(f"/api/reports/{session_id}").json()["status"] == "none"
    report = client.post(f"/api/reports/{session_id}").json()
    assert report["status"] == "done"
    assert report["counts"]["all"] == {"clear": 8, "partly": 1, "gap": 1, "total": 10}
    assert [p["position"] for p in report["content"]["improve"]] == [2, 5]
    assert all(point["quote"] in CLEAR for point in report["content"]["did_well"])
    assert len(report["answers"]) == 10
    assert client.get(f"/api/reports/{session_id}").json() == report


def test_report_needs_a_finished_interview(client, project):
    session = start(client, project)
    assert client.post(f"/api/reports/{session['id']}").status_code == 409


def test_report_is_written_once(app, client, project):
    session_id, _ = interview(client, project)
    first = client.post(f"/api/reports/{session_id}").json()
    assert client.post(f"/api/reports/{session_id}").json() == first
    assert app.state.db.one("SELECT COUNT(*) AS n FROM llm_usage WHERE purpose = 'report'")["n"] == 1


def test_counts_are_shown_when_the_limit_is_reached(app, client, project, monkeypatch):
    session_id, _ = interview(client, project, {2: GAP})

    def limited(*args):
        raise LimitReached(1_800_000_000)

    with monkeypatch.context() as patch:
        patch.setattr(app.state.reports.llm, "ask", limited)
        report = client.post(f"/api/reports/{session_id}").json()
    assert report["counts"]["all"]["gap"] == 1 and report["content"] is None and report["retry_at"]
    assert client.post(f"/api/reports/{session_id}").json()["status"] == "done"


def test_history(client, project):
    interview(client, project, {1: GAP})
    start(client, project)
    history = client.get("/api/history").json()
    assert [(h["status"], h["answered"], h["clear"], h["gap"]) for h in history] == [("active", 0, 0, 0), ("completed", 10, 9, 1)]
    assert client.get(f"/api/history?project_id={project['id'] + 1}").json() == []


def test_reports_and_history_belong_to_one_owner(client, other_client, project):
    session_id, _ = interview(client, project)
    client.post(f"/api/reports/{session_id}")
    assert other_client.get(f"/api/reports/{session_id}").status_code == 404
    assert other_client.post(f"/api/reports/{session_id}").status_code == 404
    assert other_client.get("/api/history").json() == []
    assert other_client.get(f"/api/history?project_id={project['id']}").json() == []
