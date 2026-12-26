"""The longest answers must still fit the AI's limit. Otherwise a saved interview could never continue."""

import pytest

from app.interview.follow_ups import conversation

from .helpers import start

ENGLISH = ("It keeps the storage code apart from the web layer because of testing. " * 80)[:5_000]
HINDI = ("यह कोड डेटा को अलग रखता है और मैं इसे अकेले जाँच सकता हूँ। " * 100)[:5_000]
SYMBOLS = ("x9$Kq!7@zP#4&vL " * 400)[:5_000]


@pytest.mark.parametrize("text", [ENGLISH, HINDI, SYMBOLS])
def test_the_longest_interview_can_always_be_finished(app, client, project, text):
    llm = app.state.answers.llm
    build, sizes = llm.build, []

    def measured(request, note=""):
        prompt, tokens = build(request, note)
        sizes.append(tokens)
        return prompt, tokens

    llm.build = measured
    provider = llm.provider
    judge = provider._judge
    provider._judge = lambda facts: judge(facts) | {  # always vague, so every question gets 2 follow-ups
        "verdict": "Partly clear", **({"follow_up": f"What breaks in case number {facts['round']}?"} if facts["follow_up"] else {}),
    }  # fmt: skip
    session = start(client, project, level="high")
    for _ in range(10):
        question = client.get(f"/api/sessions/{session['id']}").json()["current"]
        url = f"/api/sessions/questions/{question['id']}"
        result = client.post(f"{url}/answer", json={"text": text}).json()
        while result["status"] == "follow_up":
            body = {"text": text, "follow_up_id": result["follow_ups"][-1]["id"]}
            result = client.post(f"{url}/follow-up", json=body).json()
        assert result["status"] == "judged" and len(result["follow_ups"]) == 2, result["error"]
    report = client.post(f"/api/reports/{session['id']}").json()
    assert report["status"] == "done", report["error"]
    assert max(sizes) <= 7_000


def test_secrets_are_hidden_before_an_answer_is_cut():
    key = 'gsk_' + 'Zq8' * 14
    assert 'gsk_' not in conversation('word ' * 1_290 + key, [])


def test_a_normal_answer_is_sent_whole():
    assert conversation(ENGLISH, []) == ENGLISH
