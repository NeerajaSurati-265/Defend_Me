"""Find the libraries a project uses, and the code that uses them. Only libraries on our list count."""

import json
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from ..interview.excerpts import Excerpt, cut
from ..repo.map import classify

_SITES = json.loads((Path(__file__).parents[1] / "data" / "docs_sites.json").read_text())


@dataclass(frozen=True)
class Library:
    name: str
    imports: tuple[str, ...]
    pages: tuple[str, ...]


def _plain(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name.strip().lower()) if not name.startswith("@") else name.lower()


_BY_PACKAGE = {
    _plain(package): Library(site["library"], tuple(site.get("imports", site["packages"])), tuple(site["pages"]))
    for site in _SITES
    for package in site["packages"]
}


def packages(files: dict[str, str]) -> list[str]:
    """Package names from requirements files, pyproject.toml and package.json."""
    names: list[str] = []
    for path, content in files.items():
        name = PurePosixPath(path.lower()).name
        try:
            if re.match(r"requirements.*\.txt$", name):
                names += re.findall(r"(?m)^\s*([A-Za-z][\w.-]*)", content)
            elif name == "pyproject.toml":
                data = tomllib.loads(content)
                wanted = data.get("project", {}).get("dependencies", [])
                names += [match[0] for item in wanted if (match := re.match(r"[A-Za-z][\w.-]*", item))]
                names += data.get("tool", {}).get("poetry", {}).get("dependencies", {})
            elif name == "package.json":
                data = json.loads(content)
                names += [*data.get("dependencies", {}), *data.get("devDependencies", {})]
        except (ValueError, AttributeError, TypeError):  # a broken file only means fewer docs questions
            continue
    return names


def detect(files: dict[str, str]) -> list[Library]:
    found = (_BY_PACKAGE.get(_plain(name)) for name in packages(files))
    return list(dict.fromkeys(library for library in found if library))


def code_using(files: dict[str, str], library: Library) -> Excerpt | None:
    """The piece of code that mentions the library's imported names most often."""
    best: tuple[int, Excerpt] | None = None
    for path, content in files.items():
        if classify(path) not in ("entry", "core"):
            continue
        names = _imported_names(content, library.imports)
        if not names:
            continue
        pattern = re.compile(r"\b(?:" + "|".join(map(re.escape, sorted(names))) + r")\b")
        for piece in cut(path, content):
            count = len(pattern.findall(piece.text))
            if count and (best is None or count > best[0]):
                best = (count, piece)
    return best[1] if best else None


def _imported_names(content: str, modules: tuple[str, ...]) -> set[str]:
    names: set[str] = set()
    for module in modules:
        m = re.escape(module)
        python = rf"(?m)^\s*(?:from\s+{m}(?:\.[\w.]+)?\s+import\s+(.+)|import\s+({m}\b.*))$"
        script = rf"""(?m)^\s*import\s+(.+?)\s+from\s+["']{m}(?:/[^"']*)?["']|(?:const|let|var)\s+(.+?)\s*=\s*require\(["']{m}["']\)"""
        for match in [*re.finditer(python, content), *re.finditer(script, content)]:
            text = match[1] or match[2] or ""
            names |= set(re.findall(r"[A-Za-z_]\w*", text)) - {"import", "as", "from", "type"}
    return names
