"""Plain-code checks on every question the AI writes. A question that fails is thrown away."""

import re
from urllib.parse import quote

MAX_SOURCE_LINES = 40


def code_source(
    files: dict[str, str], repo_url: str, commit: str, path: str, start: int, end: int
) -> dict | None:
    """Build the reference to real lines, or None if they do not exist."""
    content = files.get(path)
    if content is None:
        return None
    lines = content.rstrip("\n").split("\n")
    if not 1 <= start <= end <= len(lines):
        return None
    end = min(end, start + MAX_SOURCE_LINES - 1)
    while end > start and not lines[end - 1].strip():  # no blank lines at the end
        end -= 1
    snippet = "\n".join(lines[start - 1 : end])
    if not snippet.strip():
        return None
    return {
        "type": "code",
        "path": path,
        "start": start,
        "end": end,
        "url": f"{repo_url}/blob/{commit}/{quote(path)}#L{start}-L{end}",
        "snippet": snippet,
    }


def usable_text(text: str) -> bool:
    return 12 <= len(text.strip()) <= 400


def clean_points(points: list[str]) -> list[str]:
    return [point.strip()[:200] for point in points if point.strip()][:5]


def names_exist(text: str, files: dict[str, str]) -> bool:
    """Every name in `backticks` must appear somewhere in the repo."""
    names = [re.sub(r"\(.*\)$", "", name).strip() for name in re.findall(r"`([^`]+)`", text)]
    return all(name in files or any(name in content for content in files.values()) for name in names)
