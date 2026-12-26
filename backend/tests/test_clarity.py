import json

from app.interview.clarity import Clarity, check_clarity, communication_verdict
from app.interview.judge import supported
from app.report.counts import count_results

from .helpers import CLEAR, GAP, answer, interview, start

ANSWER = "So basically it kind of saves the note, and I used size 800 for chunks."


def clarity(**changes):
    values = {"starts_with_point": True, "easy_to_follow": True, "fixes": [], "clearer_version": "It saves the note."}
    return Clarity(**(values | changes))


def test_fixes_must_quote_the_answer():
    fixes = [
        {"original": "kind of saves", "better": "saves", "why": "Sounds unsure."},
        {"original": "never said this", "better": "x", "why": "Invented."},
        {"original": "the note", "better": "The note", "why": "Nothing really changed."},
        {"original": "size 800", "better": "800 characters", "why": "Clearer."},
        {"original": "for chunks", "better": "per chunk", "why": "Third one."},
    ]
    kept = check_clarity(clarity(fixes=fixes), ANSWER, supported)["fixes"]
    assert [f["original"] for f in kept] == ["kind of saves", "size 800"]


def test_clearer_version_cannot_add_numbers():
    checked = check_clarity(clarity(clearer_version="It saves the note. It is 50 times faster."), ANSWER, supported)
    assert checked["clearer_version"] == "It saves the note."


def test_short_answers_are_not_judged():
    assert check_clarity(clarity(), "I don't know.", supported) is None
    assert communication_verdict(None) is None


def test_communication_is_counted_from_two_checks():
    notes = [(True, True), (True, False), (False, False)]
    verdicts = [communication_verdict({"starts_with_point": a, "easy_to_follow": b}) for a, b in notes]
    assert verdicts == ["Clear", "Partly clear", "Gap"]


def test_weak_english_never_changes_the_technical_counts():
    bad = {"starts_with_point": False, "easy_to_follow": False}
    counts = count_results([{"area": "Code knowledge", "verdict": "Clear", "clarity": bad}])
    assert counts["all"] == {"clear": 1, "partly": 0, "gap": 0, "total": 1}
    areas = {a["area"]: a for a in counts["areas"]}
    assert areas["Code knowledge"]["clear"] == 1 and areas["Communication"]["gap"] == 1


def test_clear_verdict_with_weak_english(client, project):
    session = start(client, project)
    result = answer(client, session["id"], "So basically " + CLEAR.replace(".", " and") + " it goes on and on and on.")
    assert result["verdict"] == "Clear"
    assert result["clarity"]["starts_with_point"] is False and result["clarity"]["easy_to_follow"] is False


def test_verdict_and_english_come_from_one_call(app, client, project):
    interview(client, project)
    assert app.state.db.one("SELECT COUNT(*) AS n FROM llm_usage WHERE purpose = 'judge'")["n"] == 10


def test_voice_answers_tell_the_ai_to_ignore_punctuation(app, client, project):
    provider, sent = app.state.answers.llm.provider, []
    complete = provider.complete
    provider.complete = lambda request, prompt: sent.append(prompt.system) or complete(request, prompt)
    question = start(client, project)["current"]
    client.post(f"/api/sessions/questions/{question['id']}/answer", json={"text": CLEAR, "input_mode": "voice"})
    assert "speech recognition" in sent[-1] and "Never comment on accent" in sent[-1]
    assert app.state.db.one("SELECT input_mode FROM answers")["input_mode"] == "voice"


def test_report_and_growth_have_communication(client, project):
    session_id, _ = interview(client, project, {2: GAP})
    report = client.post(f"/api/reports/{session_id}").json()
    assert report["counts"]["english"] == {"checked": 9, "starts_with_point": 9, "easy_to_follow": 9}
    assert report["content"]["english_habit"]
    growth = client.get(f"/api/projects/{project['id']}/growth").json()
    assert growth["areas"][-1] == {"area": "Communication", "first": {"clear": 9, "total": 9}, "latest": {"clear": 9, "total": 9}}


def test_no_audio_can_be_sent(client, project):
    question = start(client, project)["current"]
    url = f"/api/sessions/questions/{question['id']}/answer"
    assert client.post(url, files={"audio": b"x"}).status_code == 422
    assert "audio" not in json.dumps(client.get("/api/openapi.json").json())
