"""List a repo's files and pick the ones worth asking about."""

import re
from dataclasses import asdict, dataclass
from pathlib import PurePosixPath

from .fetch import FetchedRepo
from .filter import decode
from .mask import mask

MAX_STORED_FILES = 60
MAX_STORED_CHARS = 500_000

_LANGUAGES = {
    ".py": "Python", ".js": "JavaScript", ".jsx": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript",
    ".ts": "TypeScript", ".tsx": "TypeScript", ".java": "Java", ".kt": "Kotlin", ".go": "Go", ".rs": "Rust",
    ".rb": "Ruby", ".php": "PHP", ".c": "C", ".h": "C", ".cpp": "C++", ".cc": "C++", ".hpp": "C++",
    ".cs": "C#", ".swift": "Swift", ".scala": "Scala", ".dart": "Dart", ".r": "R", ".jl": "Julia",
    ".vue": "Vue", ".svelte": "Svelte", ".sql": "SQL", ".sh": "Shell", ".tf": "Terraform",
}  # fmt: skip
_ENTRY = re.compile(r"^(main|app|index|server|manage|cli|wsgi|asgi|__main__|program|streamlit_app)\.")
_CONFIG = re.compile(
    r"^(requirements.*\.txt|package\.json|pyproject\.toml|dockerfile.*|(docker-)?compose.*\.ya?ml|makefile"
    r"|.*\.config\.[cm]?[jt]s|settings\.py|config\..*|go\.mod|pom\.xml|build\.gradle|procfile|.*\.tf|.*\.prisma)$"
)
_CORE_DIRS = {"src", "app", "lib", "core", "api", "services", "service", "server", "backend", "routes",
              "models", "agents", "controllers", "handlers", "utils", "pipeline", "components", "pages"}  # fmt: skip


@dataclass(frozen=True)
class MappedFile:
    path: str
    lines: int
    kind: str  # entry, config, core, test, docs, other
    language: str | None
    read: bool = False  # True when its text is kept for questions


def classify(path: str) -> str:
    parts = PurePosixPath(path.lower()).parts
    name = parts[-1]
    suffix = PurePosixPath(name).suffix
    if {"test", "tests", "__tests__", "spec", "e2e"} & set(parts[:-1]) or re.search(
        r"(^test_|_test\.|\.test\.|\.spec\.|^conftest\.)", name
    ):
        return "test"
    if _CONFIG.match(name) or (".github" in parts and suffix in (".yml", ".yaml")):
        return "config"
    if suffix in (".md", ".rst"):
        return "docs"
    if suffix not in _LANGUAGES:
        return "other"
    return "entry" if _ENTRY.match(name) else "core"


def importance(file: MappedFile) -> float:
    """Higher means more useful for interview questions. Depth lowers it a little."""
    parts = PurePosixPath(file.path.lower()).parts
    score = {"entry": 10, "core": 8, "config": 5, "test": 3, "docs": 2, "other": 0}[file.kind]
    if _CORE_DIRS.intersection(parts[:-1]):
        score += 1
    if file.kind in ("entry", "core") and file.lines < 8:
        score -= 6  # empty modules and re-exports
    return score + min(file.lines, 300) / 200 - 0.4 * len(parts)


def build_map(repo: FetchedRepo) -> tuple[dict, dict[str, str]]:
    """Return the file map to show, and the masked text of the most important files."""
    skipped = dict(repo.skipped)
    texts: dict[str, str] = {}
    files: list[MappedFile] = []
    for path, content in repo.files.items():
        text = decode(content)
        if text is None:
            skipped["empty, too large or minified"] = skipped.get("empty, too large or minified", 0) + 1
            continue
        texts[path] = mask(text)
        language = _LANGUAGES.get(PurePosixPath(path.lower()).suffix)
        files.append(MappedFile(path, len(text.rstrip("\n").split("\n")), classify(path), language))

    files.sort(key=lambda f: (-importance(f), f.path))
    kept: dict[str, str] = {}
    room = MAX_STORED_CHARS
    for file in files:
        size = len(texts[file.path])
        if file.kind != "other" and len(kept) < MAX_STORED_FILES and size <= room:
            kept[file.path] = texts[file.path]
            room -= size

    languages: dict[str, int] = {}
    for file in files:
        if file.language:
            languages[file.language] = languages.get(file.language, 0) + file.lines
    return {
        "files": [asdict(f) | {"read": f.path in kept} for f in files],
        "skipped": skipped,
        "languages": sorted(languages, key=lambda name: -languages[name]),
    }, kept
