"""Download a repo as one archive and read it in memory.

Nothing is written to disk and nothing from the repo is ever run, so there is no
downloaded copy left to delete afterwards.
"""

import re
import tarfile
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field

import httpx

from ..errors import UserError
from .filter import skip_path
from .url import Repo

MAX_DOWNLOAD_BYTES = 60_000_000
MAX_UNPACKED_BYTES = 250_000_000
MAX_FILES = 8_000
MAX_SECONDS = 60


@dataclass
class FetchedRepo:
    commit: str
    files: dict[str, bytes] = field(default_factory=dict)
    skipped: dict[str, int] = field(default_factory=dict)  # reason -> number of files


Fetcher = Callable[[Repo, str | None], FetchedRepo | None]


class _LimitedStream:
    """A file-like view of the download that stops at the size and time limits."""

    def __init__(self, chunks: Iterator[bytes]):
        self._chunks = chunks
        self._buffer = b""
        self._total = 0
        self._deadline = time.monotonic() + MAX_SECONDS

    def read(self, size: int = -1) -> bytes:
        while size < 0 or len(self._buffer) < size:
            if time.monotonic() > self._deadline:
                raise UserError("Downloading this repo took too long. Try a smaller repo.")
            chunk = next(self._chunks, None)
            if chunk is None:
                break
            self._total += len(chunk)
            if self._total > MAX_DOWNLOAD_BYTES:
                raise UserError("This repo is too large to read. The limit is 60 MB compressed.")
            self._buffer += chunk
        if size < 0:
            size = len(self._buffer)
        data, self._buffer = self._buffer[:size], self._buffer[size:]
        return data


def fetch_repo(
    repo: Repo, known_commit: str | None, client: httpx.Client | None = None
) -> FetchedRepo | None:
    """Return the filtered files, or None if the repo is still at `known_commit`."""
    client = client or httpx.Client(timeout=15, follow_redirects=False)
    try:
        with client, client.stream("GET", repo.tarball_url) as response:
            if response.status_code == 404:
                raise UserError("GitHub can't find this repo. Check the URL, and that the repo is public.", 404)
            if response.status_code != 200:
                raise UserError(f"GitHub could not send this repo (status {response.status_code}). Try again later.", 502)
            return read_archive(_LimitedStream(response.iter_bytes()), known_commit)
    except httpx.HTTPError:
        raise UserError("Could not reach GitHub. Check your connection and try again.", 502)
    except (tarfile.TarError, EOFError, OSError):
        raise UserError("GitHub sent an archive that could not be read. Try again.", 502)


def read_archive(stream, known_commit: str | None) -> FetchedRepo | None:
    with tarfile.open(fileobj=stream, mode="r|gz") as archive:
        # GitHub writes the commit into the archive's first header.
        commit = archive.pax_headers.get("comment", "")
        if not re.fullmatch(r"[0-9a-f]{40}", commit):
            raise UserError("GitHub's archive has no commit id, so the code can't be tracked.", 502)
        if commit == known_commit:
            return None

        result = FetchedRepo(commit)
        unpacked = count = 0
        for member in archive:
            if not member.isfile():  # links and special files are never followed
                continue
            count += 1
            unpacked += member.size
            if count > MAX_FILES:
                raise UserError(f"This repo has more than {MAX_FILES} files, which is over the limit.")
            if unpacked > MAX_UNPACKED_BYTES:
                raise UserError("This repo is too large to read. The limit is 250 MB unpacked.")
            path = member.name.partition("/")[2]  # drop the "<repo>-<commit>/" folder
            reason = skip_path(path, member.size)
            if reason:
                result.skipped[reason] = result.skipped.get(reason, 0) + 1
                continue
            content = archive.extractfile(member)
            if content:
                result.files[path] = content.read()
        return result
