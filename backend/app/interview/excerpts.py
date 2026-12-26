"""Cut files into small pieces and choose the ones most worth asking about."""

import re
from collections.abc import Callable
from dataclasses import dataclass

from ..llm.tokens import count_tokens
from ..repo.map import classify

TARGET_LINES = 45
_BLOCK_START = re.compile(r"^(?:@|def |class |async def |export |function |const |public |func |fn |type |interface |[A-Za-z_].*[{:]$)")


@dataclass(frozen=True)
class Excerpt:
    path: str
    start: int  # first line, counted from 1
    end: int
    text: str

    @property
    def numbered(self) -> str:
        lines = self.text.split("\n")
        return f"FILE {self.path}\n" + "\n".join(f"{self.start + i}| {line}" for i, line in enumerate(lines))


def cut(path: str, content: str) -> list[Excerpt]:
    """Pieces of about TARGET_LINES lines that start at a function or class where possible."""
    lines = content.rstrip("\n").split("\n")
    pieces: list[Excerpt] = []
    start = 0
    while start < len(lines):
        end = min(start + TARGET_LINES, len(lines))
        if end < len(lines):
            for candidate in range(end, start + TARGET_LINES // 3, -1):
                if _BLOCK_START.match(lines[candidate]) and not lines[candidate - 1].startswith("@"):
                    end = candidate
                    break
        text = "\n".join(lines[start:end])
        if text.strip():
            pieces.append(Excerpt(path, start + 1, end, text))
        start = end
    return pieces


def choose(
    files: dict[str, str],
    times_asked: Callable[[str, int, int], int],
    token_budget: int,
    max_pieces: int = 8,
) -> list[Excerpt]:
    """Least-asked pieces first, then the most important files, spread over many files."""
    ranked = []
    for rank, (path, content) in enumerate(files.items()):
        if classify(path) == "docs":  # a README is written for people, and is an easy place for tricks
            continue
        for number, piece in enumerate(cut(path, content)):
            ranked.append((times_asked(piece.path, piece.start, piece.end), number, rank, piece))
    ranked.sort(key=lambda row: row[:3])

    chosen: list[Excerpt] = []
    room = token_budget
    for *_, piece in ranked:
        cost = count_tokens(piece.numbered)
        if cost <= room:
            chosen.append(piece)
            room -= cost
        if len(chosen) == max_pieces:
            break
    return chosen
