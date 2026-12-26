"""The AI writes the explanations of a report. Plain code checks each one against real answers."""

import re

from pydantic import BaseModel

from ..interview.judge import sentences, supported
from ..interview.levels import LEVELS, ROLES
from ..llm.base import LLMRequest
from ..llm.client import LLMClient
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


class ReportText(BaseModel):
    summary: str
    did_well: list[DidWell]
    improve: list[Improve]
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
- next_step: one small task for tomorrow, under an hour, about the most important gap.
question_number is the number at the start of each answer."""


def write_report(llm: LLMClient, session: dict, answers: list[dict]) -> dict:
    text = "\n\n".join(
        f"{a['position']}. [{a['verdict']}] Area: {a['area']}\nQuestion: {a['question'][:300]}\n"
        f"Answer: {mask(a['text'])[:500]}\nReason for the verdict: {a['reason'][:250]}"
        for a in answers
    )
    reply = llm.ask(
        LLMRequest(
            purpose="report",
            system=PROMPT.format(role=ROLES[session["role"]], level=LEVELS[session["level"]]),
            data={"answers": text},
            reply=ReportText,
            max_output_tokens=2_400,
            facts={"answers": answers},
        ),
        ReportText,
        session["id"],
        MAX_WAIT,
    )
    return check_report(reply, answers)


def check_report(reply: ReportText, answers: list[dict]) -> dict:
    by_number = {a["position"]: a for a in answers}
    evidence = "\n".join(f"{a['question']} {a['text']}" for a in answers)
    return {
        "summary": honest(supported(reply.summary, evidence, most=3)) or plain_summary(answers),
        "did_well": _did_well(reply.did_well, by_number),
        "improve": _improve(reply.improve, answers, by_number),
        "next_step": honest(reply.next_step) or _plain_next_step(answers),
    }


def _did_well(points: list[DidWell], by_number: dict[int, dict]) -> list[dict]:
    """Keep a point only if its quote really is in that answer."""
    kept, used = [], set()
    for point in points:
        answer = by_number.get(point.question_number)
        if answer and answer["verdict"] != "Gap" and point.question_number not in used and is_quote(point.quote, answer["text"]):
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


def _plain_next_step(answers: list[dict]) -> str:
    weak = next((a for v in ("Gap", "Partly clear") for a in answers if a["verdict"] == v), None)
    if weak is None:
        return "Try the next level with the same project."
    return f"Read the code behind question {weak['position']}, then answer it aloud without looking."
