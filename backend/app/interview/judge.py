"""Judge one answer. Verdict and recommended answer come from a single AI call."""

import re
from typing import Literal

from pydantic import BaseModel

from ..llm.base import LLMRequest
from ..llm.client import LLMClient
from ..repo.mask import mask
from .clarity import Clarity, check_clarity, clarity_prompt
from .follow_ups import conversation, said
from .levels import LEVELS, ROLES

Verdict = Literal["Clear", "Partly clear", "Gap"]
MAX_WAIT = 25  # someone is watching the screen, so only wait out short pauses
NO_ANSWER = "There was not enough in your answer to build on. Read the code shown here, then try saying it in your own words."


class Judgement(BaseModel):
    covered_points: list[int]
    verdict: Verdict
    reason: str
    recommended_answer: str
    clarity: Clarity


class GrillJudgement(Judgement):
    follow_up: str


FOLLOW_UP = """
- follow_up: if the verdict is "Partly clear" because something was vague or missing, one short question (one \
sentence) that pushes on exactly that part, as a tough but polite interviewer would. Never rude, never about the \
person, and never give away the answer. Do not repeat a question already asked. Otherwise an empty string."""

PROMPT = """
You are a fair interviewer judging one answer from a student interviewing for a {role} internship, level {level}.
Judge only the technical content, against expected_points, the code, and official_docs if given.
- covered_points: numbers of the expected points the answer covers, in any wording. A different but correct \
point also counts in the student's favour.
- verdict: "Clear" = correct and covers most of what matters. "Partly clear" = right direction, but vague, \
incomplete or partly wrong. "Gap" = wrong, off topic, or no real answer.
- Weak grammar or spelling must never lower the verdict.
- reason: one plain sentence, spoken to the student as "you", naming what was right or missing.
- recommended_answer: 3 to 5 short sentences the student could say aloud, in first person and simple English. \
Build it from the student's own ideas and the code shown. Never invent features, numbers, results or \
experience. If the student claimed something the code does not support, say so in the reason. If a personal \
experience is needed and the student gave none, write what they should describe, not a made-up story."""


def judge(
    llm: LLMClient, *, question: dict, source: dict | None, points: list[str], answer: str, input_mode: str,
    role: str, level: str, session_id: int, follow_ups: list[dict], may_follow_up: bool,
) -> dict:  # fmt: skip
    everything = said(answer, follow_ups)
    data = {
        "question": question["text"],
        "expected_points": "\n".join(f"{i}. {point}" for i, point in enumerate(points, start=1)),
        "student_answer": mask(conversation(answer, follow_ups)),
    }
    if source:
        data["code"] = f"{source['path']}, from line {source['start']}\n{source['snippet']}"
    if source and "docs" in source:
        data["official_docs"] = f"{source['docs']['title']}\n{source['docs']['quote']}"
    shape = GrillJudgement if may_follow_up else Judgement
    result = llm.ask(
        LLMRequest(
            purpose="judge",
            system=PROMPT.format(role=ROLES[role], level=LEVELS[level]) 
            + clarity_prompt(input_mode)
            + (FOLLOW_UP if may_follow_up else ""),
            data=data,
            reply=shape,
            max_output_tokens=2_300,
            shrinkable=("code",) if source else (),
            facts={"answer": everything, "points": points, "question": question["text"], "follow_up": may_follow_up,
                   "round": len(follow_ups)},
        ),
        shape,
        session_id,
        MAX_WAIT,
    )
    evidence = "\n".join([*data.values(), everything])
    return {
        "verdict": checked_verdict(result, len(points)),
        "reason": result.reason.strip(),
        "recommended_answer": supported(result.recommended_answer, evidence) or NO_ANSWER,
        "clarity": check_clarity(result.clarity, everything, supported),
        "follow_up": result.follow_up.strip() if isinstance(result, GrillJudgement) else "",
    }


def checked_verdict(result: Judgement, points: int) -> Verdict:
    """An answer that covers none of the expected points cannot be fully clear."""
    covered = {number for number in result.covered_points if 1 <= number <= points}
    return "Partly clear" if result.verdict == "Clear" and not covered else result.verdict


def sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+", text.strip()) if part.strip()]


def supported(text: str, evidence: str, most: int = 5) -> str:
    """Drop sentences with a number that is in neither the answer nor the code. Keep at most 5 sentences."""
    known = set(re.findall(r"\d+(?:\.\d+)?", evidence))
    kept = [s for s in sentences(text) if set(re.findall(r"\d+(?:\.\d+)?", s)) <= known]
    return " ".join(kept[:most])
