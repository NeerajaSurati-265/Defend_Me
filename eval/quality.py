"""Measure the app's quality against my own labels. See eval/README.md.

Run from the backend folder:
    uv run python ../eval/quality.py export     write the files to label (never overwrites one)
    uv run python ../eval/quality.py judge      ask the AI to judge my 20 answers (uses credits)
    uv run python ../eval/quality.py score      print the numbers for the README
"""

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "backend"))

NOT_MEASURED = "not measured yet"
WANTED = {"questions": 40, "verdicts": 20, "reports": 5}
COLUMNS = {
    "questions": ["question_id", "repo", "level", "question", "source", "useful (yes/no)", "correct (yes/no)"],
    "verdicts": ["question_id", "question", "source", "my_answer", "type (good/vague/wrong)",
                 "my_label (Clear/Partly clear/Gap)", "app_verdict"],
    "reports": ["report", "criticism", "my_answer_it_is_about", "matches_what_i_said (yes/no)"],
}  # fmt: skip


def read(name: str, folder: Path = HERE) -> list[dict]:
    path = folder / f"{name}.csv"
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def write(name: str, rows: list[dict], folder: Path = HERE) -> None:
    with (folder / f"{name}.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, COLUMNS[name])
        writer.writeheader()
        writer.writerows(rows)


def _place(source: dict | None) -> str:
    return f"{source['path']} {source['start']}-{source['end']}" if source else "(common question)"


def export(db, folder: Path = HERE) -> list[str]:
    """Fill in what the app knows. Every label stays blank."""
    questions = db.all(
        """SELECT q.id, q.text, q.source_ref, s.level, p.repo_url FROM questions q
           JOIN sessions s ON s.id = q.session_id JOIN projects p ON p.id = s.project_id
           WHERE q.kind IN ('code', 'docs', 'resume') GROUP BY q.text ORDER BY q.id"""
    )
    rows = {
        "questions": [
            {"question_id": q["id"], "repo": q["repo_url"], "level": q["level"], "question": q["text"],
             "source": _place(json.loads(q["source_ref"]))}
            for q in questions[: WANTED["questions"]]
        ],
        "verdicts": [
            {"question_id": q["id"], "question": q["text"], "source": _place(json.loads(q["source_ref"]))}
            for q in questions[: WANTED["verdicts"]]
        ],
        "reports": [],
    }  # fmt: skip
    for report in db.all("SELECT session_id, content FROM reports WHERE status = 'done' ORDER BY id LIMIT ?", WANTED["reports"]):
        for item in json.loads(report["content"])["improve"]:
            answer = db.one(
                """SELECT a.text FROM answers a JOIN questions q ON q.id = a.question_id
                   WHERE q.session_id = ? AND q.position = ?""",
                report["session_id"], item["position"],
            )  # fmt: skip
            rows["reports"].append({
                "report": report["session_id"], "criticism": item["what_went_wrong"],
                "my_answer_it_is_about": answer["text"] if answer else "",
            })  # fmt: skip
    notes = []
    for name, new in rows.items():
        if read(name, folder):
            notes.append(f"{name}.csv already has rows, so it was left as it is.")
        elif not new:
            notes.append(f"{name}.csv: nothing to export yet. Finish some interviews first.")
        else:
            write(name, new, folder)
            notes.append(f"{name}.csv: {len(new)} rows to label.")
    return notes


def judge_answers(db, llm, folder: Path = HERE) -> int:
    """Judge the answers I wrote. Rows without an answer, or already judged, are skipped."""
    from app.interview.judge import judge

    rows, done = read("verdicts", folder), 0
    for row in rows:
        if not row["my_answer"].strip() or row["app_verdict"]:
            continue
        question = db.one(
            "SELECT q.*, s.role, s.level FROM questions q JOIN sessions s ON s.id = q.session_id WHERE q.id = ?",
            int(row["question_id"]),
        )
        result = judge(
            llm, question=question, source=json.loads(question["source_ref"]),
            points=json.loads(question["expected_points"]), answer=row["my_answer"], input_mode="typed",
            role=question["role"], level=question["level"], session_id=None, follow_ups=[], may_follow_up=False,
        )  # fmt: skip
        row["app_verdict"] = result["verdict"]
        done += 1
        write("verdicts", rows, folder)  # after each one, so a limit loses nothing
    return done


def _share(rows: list[dict], column: str, good=lambda value: value.lower() == "yes") -> str:
    """'31 of 40', or 'not measured yet' while there are no labels."""
    labelled = [row[column].strip() for row in rows if (row.get(column) or "").strip()]
    return f"{sum(map(good, labelled))} of {len(labelled)}" if labelled else NOT_MEASURED


def score(folder: Path = HERE) -> list[str]:
    questions, verdicts, reports = (read(name, folder) for name in COLUMNS)
    label = COLUMNS["verdicts"][5]
    both = [r for r in verdicts if (r.get(label) or "").strip() and (r.get("app_verdict") or "").strip()]
    wrong = [r for r in both if r[label].strip().lower() != r["app_verdict"].strip().lower()]
    lines = [
        f"Questions I marked useful: {_share(questions, COLUMNS['questions'][5])} (goal: 40 labelled)",
        f"Questions I marked correct: {_share(questions, COLUMNS['questions'][6])}",
        f"Verdicts that match mine: {f'{len(both) - len(wrong)} of {len(both)}' if both else NOT_MEASURED} (goal: 20 labelled)",
        f"Criticisms that match what I said: {_share(reports, COLUMNS['reports'][3])} (goal: 5 reports)",
    ]
    return lines + [f"  Different: app {r['app_verdict']}, me {r[label]}: {r['question']}" for r in wrong]


def main(command: str) -> None:
    if command == "score":
        print("\n".join(score()))
        return
    from app.config import load_settings
    from app.main import create_app

    settings = load_settings()
    if settings.mode != "real":
        raise SystemExit("This needs the real AI. Fake or sample data must never be measured. See docs/TODO_FOR_ME.md.")
    app = create_app(settings)
    if command == "export":
        print("\n".join(export(app.state.db)))
    else:
        print(f"{judge_answers(app.state.db, app.state.answers.llm)} answers judged.")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("export", "judge", "score"):
        raise SystemExit(__doc__)
    main(sys.argv[1])
