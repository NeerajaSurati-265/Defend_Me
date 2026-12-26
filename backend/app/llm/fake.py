"""A free, offline provider for development and tests. Its output is predictable, not smart."""

import json
import re

from .base import LLMError, LLMReply, LLMRequest, Prompt

_DEFINITION = re.compile(r"^\s*(?:export\s+)?(?:async\s+)?(?:def|class|function|const)\s+([A-Za-z_]\w*)")

_STYLES = {
    "simple": [("Code knowledge", "return value", "What does `{0}` return or change?"),
               ("Code knowledge", "inputs", "Which inputs does `{0}` need, and where do they come from?"),
               ("Tools and docs", "library use", "Which library does `{0}` rely on, and for what?")],
    "medium": [("Design decisions", "structure", "Why is `{0}` separate from the code around it?"),
               ("Tools and docs", "library choice", "Which library choice affects `{0}` most, and why did you make it?"),
               ("Problem solving", "wrong input", "How does `{0}` behave when its input is wrong?")],
    "high": [("Problem solving", "traffic", "Traffic is 100x tomorrow. What breaks first in `{0}`?"),
             ("Design decisions", "replacement", "You must replace `{0}` next week. What makes that hard?"),
             ("Tools and docs", "library failure", "The library behind `{0}` stops being maintained. What now?")],
}  # fmt: skip


class FakeProvider:
    name = "fake"
    schema_in_prompt = False

    def complete(self, request: LLMRequest, prompt: Prompt) -> LLMReply:
        handler = getattr(self, f"_{request.purpose}", None)
        if handler is None:
            raise LLMError(f"The fake AI has no answer for '{request.purpose}'.")
        return LLMReply(json.dumps(handler(request.facts)))

    def _generate(self, facts: dict) -> dict:
        """Questions about functions that really are in the excerpts."""
        found = []
        for style in _STYLES[facts["level"]]:
            for piece in facts["excerpts"]:
                for offset, line in enumerate(piece.text.split("\n")):
                    match = _DEFINITION.match(line)
                    if match and not match[1].startswith("_"):
                        found.append((style, piece, piece.start + offset, match[1]))
        questions = []
        for (area, topic, text), piece, line, name in found:
            text = text.format(name)
            if len(questions) < facts["count"] and text not in facts["avoid"].short_list(10_000):
                questions.append({
                    "text": text, "area": area, "topic": f"{name} {topic}", "path": piece.path,
                    "start_line": line, "end_line": min(line + 11, piece.end),
                    "expected_points": [f"What {name} is responsible for", "A reason based on the code"],
                })  # fmt: skip
        return {"questions": questions}

    def _generate_common(self, facts: dict) -> dict:
        start = len(facts["avoid"].short_list(10_000))
        return {"questions": [
            {"text": f"Practice question {start + i}: which choice number{start + i} would you explain?",
             "area": "Design decisions", "topic": f"choice number{start + i}", "expected_points": ["A choice", "A reason"]}
            for i in range(facts["count"])
        ]}  # fmt: skip

    def _judge(self, facts: dict) -> dict:
        """Longer answers get better verdicts. This only exists to exercise the screens."""
        words = len(facts["answer"].split())
        unsure = "don't know" in facts["answer"].lower() or "not sure" in facts["answer"].lower()
        verdict = "Gap" if unsure or words < 6 else "Partly clear" if words < 20 else "Clear"
        covered = {"Gap": 0, "Partly clear": 1, "Clear": len(facts["points"])}[verdict]
        reasons = {
            "Gap": "Fake verdict: your answer was very short or unsure.",
            "Partly clear": "Fake verdict: your answer had some detail, but not much.",
            "Clear": "Fake verdict: your answer was long enough.",
        }
        first = re.split(r"(?<=[.!?])\s", facts["answer"].strip())[0].rstrip(".")
        return {
            "covered_points": list(range(1, covered + 1)),
            "verdict": verdict,
            "reason": reasons[verdict],
            "recommended_answer": f"This is a fake recommended answer. You began with: {first}. "
            f"A full answer would also cover this: {facts['points'][-1].lower()}.",
            "clarity": {
                "starts_with_point": not facts["answer"].lower().startswith(("so ", "well", "basically")),
                "easy_to_follow": max(len(s.split()) for s in re.split(r"[.!?]", facts["answer"])) <= 30,
                "fixes": [{"original": "kind of", "better": "partly", "why": "Fake note: it sounds unsure."}],
                "clearer_version": f"Fake clearer version. {facts['answer'].strip()}",
            },
            **({"follow_up": ["Fake follow-up: what happens when that fails?", "Fake second follow-up: how would you notice the problem?"][facts["round"]] if verdict == "Partly clear" else ""}
               if facts["follow_up"] else {}),
        }  # fmt: skip

    def _docs(self, facts: dict) -> dict:
        questions = []
        for i, pair in enumerate(facts["pairs"], start=1):
            line = next(line for line in pair.docs.split("\n") if len(line.split()) >= 8)
            questions.append({
                "library_number": i, "text": f"The {pair.library} docs describe other ways to do what `{pair.code.path}` does. Why did you choose yours?",
                "docs_quote": " ".join(line.split()[:14]), "path": pair.code.path, "start_line": pair.code.start,
                "end_line": min(pair.code.start + 11, pair.code.end), "topic": f"{pair.library} docs choice",
                "expected_points": ["What the docs say", "Why this choice fits the project"],
            })  # fmt: skip
        return {"questions": questions}

    def _report(self, facts: dict) -> dict:
        answers = facts["answers"]
        weak = [a for a in answers if a["verdict"] != "Clear"]
        return {
            "summary": "This is a fake summary for testing the report screen. The counts below are real counts of fake "
            "verdicts.",
            "did_well": [
                {"question_number": a["position"], "quote": " ".join(a["text"].split()[:9]), "point": "Fake praise: you gave a full answer."}
                for a in answers if a["verdict"] == "Clear"
            ][:3],
            "improve": [
                {"question_number": a["position"], "what_went_wrong": "Fake note: this answer was too short.",
                 "why_it_matters": "Interviewers look for reasons, not only facts.",
                 "practice_question": f"Explain this again in more detail: {a['question']}"}
                for a in weak
            ][:3],
            "safer_wordings": [
                {"line_number": i, "wording": "Fake wording: worked on " + risk["bullet"].split()[-1]}
                for i, risk in enumerate(facts["risks"], start=1)
            ],
            "english_habit": "Fake note: start with the point, then explain.",
            "next_step": "Fake task: pick one question from this report and answer it aloud.",
        }  # fmt: skip

    def _reword(self, facts: dict) -> dict:
        return {"questions": [
            {"gap_number": i, "text": f"Second look, try {len(facts['wordings'][gap['id']])}: how would you teach {gap['topic']}?"}
            for i, gap in enumerate(facts["gaps"], start=1)
        ]}  # fmt: skip

    def _resume(self, facts: dict) -> dict:
        """Says a line is supported when one of its longer words is in the code."""
        items = []
        for i, piece in facts["found"].items():
            words = [w for w in re.findall(r"[A-Za-z]{5,}", facts["bullets"][i]) if w.lower() in piece.text.lower()]
            items.append({
                "bullet_number": i + 1, "supported": bool(words), "path": piece.path if words else "",
                "start_line": piece.start if words else 0, "end_line": min(piece.start + 19, piece.end) if words else 0,
                "question": f"Your resume mentions {words[0]}. How does it work here?" if words else "",
                "area": "Code knowledge", "topic": f"resume {words[0]}" if words else "",
                "expected_points": ["What it does", "Where it is used"] if words else [],
            })  # fmt: skip
        return {"items": items}
