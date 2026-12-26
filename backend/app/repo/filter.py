"""Decide which files are worth reading."""

import re
from pathlib import PurePosixPath

MAX_FILE_BYTES = 200_000

_SKIP_DIRS = {
    "node_modules", "vendor", "venv", ".venv", "env", "site-packages", "bower_components",
    "dist", "build", "out", "target", ".next", ".nuxt", "coverage", "__pycache__", ".git",
    ".idea", ".vscode", ".gradle", ".terraform", ".pytest_cache", "migrations",
}  # fmt: skip
_LOCK_FILES = {
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb", "bun.lock", "poetry.lock",
    "uv.lock", "pipfile.lock", "cargo.lock", "composer.lock", "gemfile.lock", "go.sum",
}  # fmt: skip
_SECRET_NAME = re.compile(
    r"(^\.env($|\.)|\.(pem|key|p12|pfx|jks|keystore|kdbx|ppk)$|^id_(rsa|dsa|ecdsa|ed25519)"
    r"|^\.(npmrc|pypirc|netrc|htpasswd)$|credentials?(\.|$)|^secrets?\.|service[-_]?account.*\.json$)"
)
_SAFE_SECRET_NAME = re.compile(r"\.(example|sample|template|dist)$")
_TEXT_SUFFIXES = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte", ".java", ".kt", ".go",
    ".rs", ".rb", ".php", ".c", ".h", ".cpp", ".hpp", ".cc", ".cs", ".swift", ".scala", ".dart",
    ".r", ".jl", ".sql", ".sh", ".bash", ".ps1", ".html", ".css", ".scss", ".json", ".yaml",
    ".yml", ".toml", ".ini", ".cfg", ".tf", ".md", ".rst", ".txt", ".graphql", ".proto", ".prisma",
    ".xml", ".gradle", ".conf", ".example",
}  # fmt: skip
_TEXT_NAMES = {"dockerfile", "makefile", "procfile", "jenkinsfile", "gemfile", "pipfile", "go.mod"}


def skip_path(path: str, size: int) -> str | None:
    """Return a short reason to skip this file, or None to read it."""
    parts = PurePosixPath(path.lower()).parts
    if not parts:
        return "other"
    name, suffix = parts[-1], PurePosixPath(parts[-1]).suffix
    if _SKIP_DIRS.intersection(parts[:-1]):
        return "dependencies and build output"
    if name in _LOCK_FILES:
        return "lock files"
    if _SECRET_NAME.search(name) and not _SAFE_SECRET_NAME.search(name):
        return "possible secrets"
    if suffix == ".ipynb":
        return "notebooks"
    if suffix not in _TEXT_SUFFIXES and name not in _TEXT_NAMES and not name.startswith("dockerfile"):
        return "images, data and other files"
    if ".min." in name or size > MAX_FILE_BYTES:
        return "empty, too large or minified"
    return None


def decode(content: bytes) -> str | None:
    """Return the file as text, or None if it is binary, empty or machine-made."""
    if b"\0" in content:
        return None
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError:
        return None
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if not text.strip() or max(map(len, text.split("\n"))) > 2_000:
        return None
    return text
