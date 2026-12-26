import importlib.util
from pathlib import Path

import pytest

from .helpers import GAP, interview

SCRIPT = Path(__file__).parents[2] / "eval" / "quality.py"
spec = importlib.util.spec_from_file_location("quality", SCRIPT)
quality = importlib.util.module_from_spec(spec)
spec.loader.exec_module(quality)

USEFUL, CORRECT = quality.COLUMNS["questions"][5:]
LABEL = quality.COLUMNS["verdicts"][5]


def test_nothing_is_measured_without_my_labels(app, client, project, tmp_path):
    session_id, _ = interview(client, project, {4: GAP})
    client.post(f"/api/reports/{session_id}")
    quality.export(app.state.db, tmp_path)
    assert quality.read("questions", tmp_path) and quality.read("reports", tmp_path)
    for name in quality.COLUMNS:  # every label is blank
        for row in quality.read(name, tmp_path):
            assert not any(value for column, value in row.items() if "(" in column)
    assert sum("not measured yet" in line for line in quality.score(tmp_path)) == 4


def test_export_never_overwrites_my_labels(app, client, project, tmp_path):
    interview(client, project)
    quality.write("questions", [{"question_id": 1, USEFUL: "yes"}], tmp_path)
    quality.export(app.state.db, tmp_path)
    assert [row[USEFUL] for row in quality.read("questions", tmp_path)] == ["yes"]


def test_score_counts_only_labelled_rows(tmp_path):
    quality.write("questions", [{USEFUL: "yes", CORRECT: "no"}, {USEFUL: "Yes"}, {USEFUL: "no"}, {}], tmp_path)
    quality.write("verdicts", [
        {LABEL: "Clear", "app_verdict": "Clear"}, {LABEL: "Gap", "app_verdict": "Partly clear", "question": "Why?"},
        {LABEL: "Gap"}, {"app_verdict": "Clear"},
    ], tmp_path)  # fmt: skip
    text = "\n".join(quality.score(tmp_path))
    assert "useful: 2 of 3" in text and "correct: 0 of 1" in text and "match mine: 1 of 2" in text
    assert "app Partly clear, me Gap: Why?" in text


def test_only_my_written_answers_are_judged(app, client, project, tmp_path):
    interview(client, project)
    quality.export(app.state.db, tmp_path)
    rows = quality.read("verdicts", tmp_path)
    rows[0]["my_answer"] = GAP
    quality.write("verdicts", rows, tmp_path)
    assert quality.judge_answers(app.state.db, app.state.answers.llm, tmp_path) == 1
    judged = quality.read("verdicts", tmp_path)
    assert judged[0]["app_verdict"] == "Gap" and judged[0][LABEL] == "" and judged[1]["app_verdict"] == ""


def test_fake_data_can_not_be_measured(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    monkeypatch.setenv("SAMPLE_DATA", "0")
    with pytest.raises(SystemExit, match="real AI"):
        quality.main("export")
