"""The optional live app URL. It only adds context; the repo is always enough."""

from typing import Protocol

from ..repo.mask import mask
from .fetch import Page, PageUnavailable, check_url

KEEP_CHARS = 1_500
LITTLE_TEXT = 200


class PageReader(Protocol):
    def __call__(self, url: str, allowed_host: str | None = None) -> Page: ...


def read_live_page(read_page: PageReader, url: str) -> dict:
    """Blocked addresses raise an error. A page that can't be read gives a note, and the repo is used alone."""
    url = url.strip()
    if not url:
        return {"url": None, "text": "", "note": None}
    check_url(url)
    try:
        page = read_page(url)
    except PageUnavailable as problem:
        return {"url": url, "text": "", "note": f"{problem.message} Questions use only the repo."}
    if len(page.text) < LITTLE_TEXT:
        return {"url": url, "text": "", "note": "This page has little readable text. Questions use only the repo."}
    return {"url": url, "text": mask(f"{page.title}\n{page.text}")[:KEEP_CHARS], "note": None}
