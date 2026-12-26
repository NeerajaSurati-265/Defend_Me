"""Accept only https://github.com/<owner>/<repo>. Everything else is refused."""

import re
from dataclasses import dataclass

from ..errors import UserError

_PATTERN = re.compile(
    r"https://github\.com/"
    r"(?P<owner>[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?)/"
    r"(?P<repo>[A-Za-z0-9._-]{1,100}?)(?:\.git)?/?",
    re.ASCII,
)


@dataclass(frozen=True)
class Repo:
    owner: str
    name: str

    @property
    def url(self) -> str:
        return f"https://github.com/{self.owner}/{self.name}"

    @property
    def tarball_url(self) -> str:
        return f"https://codeload.github.com/{self.owner}/{self.name}/tar.gz/HEAD"


def parse_repo_url(text: str) -> Repo:
    match = _PATTERN.fullmatch(text.strip())
    if not match or match["repo"] in (".", ".."):
        raise UserError("Use a public GitHub repo URL like https://github.com/owner/repo.")
    # GitHub ignores case, so one spelling means one project.
    return Repo(match["owner"].lower(), match["repo"].lower())
