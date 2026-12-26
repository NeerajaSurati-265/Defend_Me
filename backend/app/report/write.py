"""The AI writes the explanations of a report. Plain code checks each one against real answers."""

import re

from pydantic import BaseModel

from ..interview.follow_ups import said
from ..interview.judge import sentences, supported
from ..interview.levels import LEVELS, ROLES
from ..llm.base import LLMRequest
from ..llm.client import LLMClient
from ..llm.tokens import shorten
from ..repo.mask import mask

MAX_WAIT = 65
MAX_POINTS = 3


class DidWell(BaseModel):
    question_number: int
    quote: str
    point: str


class Improve(BaseModel):
    question_number: int
    what_went_wrong: str
    why_it_matters: str
    practice_question: str


class SaferWording(BaseModel):
    line_number: int
    wording: str


class ReportText(BaseModel):
    summary: str
    did_well: list[DidWell]
    improve: list[Improve]
    safer_wordings: list[SaferWording]
    english_habit: str
    next_step: str


PROMPT = """
You write the feedback report for a practice interview, to the student as "you". Role: {role}. Level: {level}. \
Be honest, specific and kind. Use short sentences in simple English.
- summary: 2 or 3 sentences on how ready they are for this role and level, based only on these answers. \
No scores, no percentages, and never say whether they will get a job or pass an interview.
- did_well: up to 3 points. quote: 4 to 20 words copied exactly from their answer. point: why it was good.
- improve: the 3 most important of the answers marked Gap or Partly clear, Gap first (fewer if there are \
fewer). what_went_wrong: about that answer only. why_it_matters: why an interviewer would care. \
practice_question: one new question on the same topic.
- english_habit: one or two sentences on the one speaking habit to fix first, based on the "How it was said" \
notes. Never mention accent or count filler words. If nothing needs fixing, say what to keep doing.
- next_step: one small task for tomorrow, under an hour, about the most important gap.
- safer_wordings: one for each line in resume_lines_at_risk (empty list if there are none). Rewrite it so \
that the student can defend it: smaller claims, no new facts or numbers.
question_number is the number at the start of each answer."""


def write_report(llm: LLMClient, session: dict, answers: list[dict], risks: list[dict]) -> dict:
    text = "\n\n".join(
        f"{a['position']}. [{a['verdict']}] Area: {a['area']}\nQuestion: {a['question'][:300]}\n"
        f"Answer: {shorten(mask(_said(a))[:500], 160)}\nReason for the verdict: {a['reason'][:250]}\n{_how_it_was_said(a['clarity'])}"
        for a in answers
    )
    data = {"answers": text}
    if risks:
        data["resume_lines_at_risk"] = "\n".join(
            f"{i}. {mask(risk['bullet'])} (Problem: {RISK_TEXT[risk['problem']]})" for i, risk in enumerate(risks, start=1)
        )
    reply = llm.ask(
        LLMRequest(
            purpose="report",
            system=PROMPT.format(role=ROLES[session["role"]], level=LEVELS[session["level"]]),
            data=data,
            reply=ReportText,
            max_output_tokens=2_400,
            facts={"answers": answers, "risks": risks},
        ),
        ReportText,
        session["id"],
        MAX_WAIT,
    )
    return check_report(reply, answers, risks)


def _said(answer: dict) -> str:
    return said(answer["text"], answer.get("follow_ups", []))


def _how_it_was_said(clarity: dict | None) -> str:
    if clarity is None:
        return "How it was said: too short to judge"
    point = "started with the point" if clarity["starts_with_point"] else "did not start with the point"
    follow = "easy to follow" if clarity["easy_to_follow"] else "hard to follow"
    return f"How it was said: {point}, {follow}"


def check_report(reply: ReportText, answers: list[dict], risks: list[dict] = []) -> dict:
    by_number = {a["position"]: a for a in answers}
    evidence = "\n".join(f"{a['question']} {_said(a)}" for a in answers)
    return {
        "summary": honest(supported(reply.summary, evidence, most=3)) or plain_summary(answers),
        "did_well": _did_well(reply.did_well, by_number),
        "improve": _improve(reply.improve, answers, by_number),
        "resume": _safer(reply.safer_wordings, risks),
        "english_habit": honest(reply.english_habit) or _plain_habit(answers),
        "next_step": honest(reply.next_step) or _plain_next_step(answers),
    }


RISK_TEXT = {
    "no_code": "No code for this line was found in the files that were read.",
    "not_defended": "You could not fully defend this line.",
}


def resume_risks(checks: list[dict], answers: list[dict]) -> list[dict]:
    """Resume lines without code behind them, or whose question did not get a clear answer."""
    risks = []
    for check in checks:
        answer = next((a for a in answers if a["kind"] == "resume" and a["topic"] == check["topic"]), None)
        if check["status"] == "not_found":
            risks.append({"bullet": check["bullet"], "problem": "no_code", "position": None})
        elif answer and answer["verdict"] != "Clear":
            risks.append({"bullet": check["bullet"], "problem": "not_defended", "position": answer["position"]})
    return risks


def _safer(wordings: list[SaferWording], risks: list[dict]) -> list[dict]:
    """Every risky line, with a new wording only if it adds no new numbers."""
    by_line = {item.line_number: item.wording for item in wordings}
    return [
        risk | {"reason": RISK_TEXT[risk["problem"]],
                "safer_wording": supported(by_line.get(i, ""), risk["bullet"]) or None}
        for i, risk in enumerate(risks, start=1)
    ]  # fmt: skip


def _did_well(points: list[DidWell], by_number: dict[int, dict]) -> list[dict]:
    """Keep a point only if its quote really is in that answer."""
    kept, used = [], set()
    for point in points:
        answer = by_number.get(point.question_number)
        if answer and answer["verdict"] != "Gap" and point.question_number not in used and is_quote(point.quote, _said(answer)):
            used.add(point.question_number)
            kept.append({"position": point.question_number, "quote": point.quote.strip(" \"'“”"), "point": honest(point.point)})
    return kept[:MAX_POINTS]


def _improve(points: list[Improve], answers: list[dict], by_number: dict[int, dict]) -> list[dict]:
    """Keep a criticism only if that answer was not clear. Fill missing ones from the verdicts."""
    kept: dict[int, dict] = {}
    for point in points:
        answer = by_number.get(point.question_number)
        if answer and answer["verdict"] != "Clear" and point.question_number not in kept:
            kept[point.question_number] = {
                "what_went_wrong": honest(point.what_went_wrong) or answer["reason"],
                "why_it_matters": honest(point.why_it_matters) or PLAIN_WHY,
                "practice_question": point.practice_question.strip() or answer["question"],
            }
    missed = sorted((a for a in answers if a["verdict"] != "Clear"), key=lambda a: a["verdict"] != "Gap")
    for answer in missed:
        if len(kept) >= MAX_POINTS:
            break
        kept.setdefault(answer["position"], {
            "what_went_wrong": answer["reason"], "why_it_matters": PLAIN_WHY, "practice_question": answer["question"],
        })  # fmt: skip
    ordered = [a["position"] for a in missed if a["position"] in kept][:MAX_POINTS]
    return [{"position": number, **kept[number]} for number in ordered]


PLAIN_WHY = "Interviewers expect you to explain the choices in a project you built."

_PROMISE = re.compile(
    r"\d\s*(%|percent)|\b(hired|job offer|get an offer|(get|land|win) (the|this|a|an) (job|role|offer|internship|position)"
    r"|(pass|fail|clear|ace) (the|this|your|an|any) (real )?interview|be selected|be rejected)\b",
    re.I,
)


def honest(text: str) -> str:
    """Drop sentences with percentages or predictions about getting a job."""
    return " ".join(s for s in sentences(text) if not _PROMISE.search(s))


def is_quote(quote: str, answer: str) -> bool:
    def plain(text: str) -> str:
        return " ".join(re.findall(r"\w+", text.lower()))

    return len(plain(quote).split()) >= 3 and f" {plain(quote)} " in f" {plain(answer)} "


def plain_summary(answers: list[dict]) -> str:
    clear = sum(a["verdict"] == "Clear" for a in answers)
    return f"You gave a clear answer to {clear} of {len(answers)} questions. The points below show where to work next."


def _plain_habit(answers: list[dict]) -> str:
    notes = [a["clarity"] for a in answers if a.get("clarity")]
    if not notes:
        return "Your answers were too short to judge. Aim for three or four sentences."
    late = sum(not n["starts_with_point"] for n in notes)
    hard = sum(not n["easy_to_follow"] for n in notes)
    if late == hard == 0:
        return "Keep starting with the point and using short sentences."
    if late >= hard:
        return "Start with the point. Answer the question in your first sentence, then explain."
    return "Use shorter sentences. Say one idea, stop, then say the next."


def _plain_next_step(answers: list[dict]) -> str:
    weak = next((a for v in ("Gap", "Partly clear") for a in answers if a["verdict"] == v), None)
    if weak is None:
        return "Try the next level with the same project."
    return f"Read the code behind question {weak['position']}, then answer it aloud without looking."
