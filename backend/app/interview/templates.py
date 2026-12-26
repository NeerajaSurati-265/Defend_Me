"""Questions built by plain code from real functions, for when the AI gives too few good ones."""

import re
from collections.abc import Iterator

from .question import Question

_FUNCTION = re.compile(
    r"^\s*(?:export\s+)?(?:default\s+)?(?:public\s+|private\s+|static\s+)*(?:async\s+)?"
    r"(?:def|function|func|fn|class)\s+(?:\([^)]*\)\s*)?([A-Za-z_]\w*)"
    r"|^\s*(?:export\s+)?const\s+([A-Za-z_]\w*)\s*=\s*(?:async\s*)?\([^)]*\)\s*(?::[^=]+)?=>"
)
_TEMPLATES = {
    "simple": [
        ("Code knowledge", "purpose", "What does `{name}` in `{path}` do, and who calls it?",
         ["What it takes in", "What it returns or changes", "Where it is used"]),
        ("Code knowledge", "steps", "Go through the steps inside `{name}` in `{path}`, in order.",
         ["The main steps in the right order", "What each step is for"]),
    ],
    "medium": [
        ("Design decisions", "reason", "Why did you write `{name}` in `{path}` this way? What else could you have done?",
         ["What it is responsible for", "A real alternative", "Why this one fits"]),
        ("Problem solving", "bad input", "What happens in `{name}` in `{path}` when the input is wrong or missing?",
         ["What the code does today", "What the caller sees", "Whether that is good enough"]),
    ],
    "high": [
        ("Problem solving", "failure", "How could `{name}` in `{path}` fail in production, and how would you notice?",
         ["A realistic failure", "Its effect on users", "How it would be noticed", "A fix"]),
        ("Problem solving", "scale", "What happens to `{name}` in `{path}` with 100 times more data or users?",
         ["What grows", "What breaks first", "A first change to make"]),
    ],
}  # fmt: skip


def template_questions(files: dict[str, str], level: str, make_source) -> Iterator[Question]:
    for style in range(2):
        for path, content in files.items():
            lines = content.split("\n")
            for number, line in enumerate(lines, start=1):
                match = _FUNCTION.match(line)
                name = match and (match[1] or match[2])
                if not name or name.startswith("__") or name.lower().startswith("test"):
                    continue
                area, topic, text, points = _TEMPLATES[level][style]
                source = make_source(path, number, min(number + 19, len(content.rstrip("\n").split("\n"))))
                if source:
                    yield Question("code", text.format(name=name, path=path), area, f"{name} {topic}", points, source)


def template_common(files: dict[str, str]) -> Iterator[Question]:
    for path in files:
        yield Question(
            "common",
            f"Pretend I have never seen `{path}`. Why does it exist, and what would you improve in it?",
            "Design decisions",
            f"{path} review",
            ["What it is for", "How it connects to the rest", "One honest improvement"],
        )
