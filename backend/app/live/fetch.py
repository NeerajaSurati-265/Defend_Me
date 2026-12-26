"""Read one public web page safely. Used for live app URLs and official docs.

A URL from a user could point at this machine or its network (SSRF). So the address
is looked up here, checked, and then connected to directly. Looking it up again
later could give a different, private address. Every redirect is checked the same way.
"""

import ipaddress
import socket
import time
import zlib
from collections.abc import Callable
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

import httpx

from ..errors import UserError

MAX_BYTES = 2_000_000
MAX_SECONDS = 15
MAX_REDIRECTS = 4
PORTS = {"http": 80, "https": 443}

BLOCKED = "Only public web pages can be read. This address is local, private or not allowed."


class PageBlocked(UserError):
    """The address is not allowed."""


class PageUnavailable(UserError):
    """The address is allowed, but the page could not be read."""


@dataclass(frozen=True)
class Page:
    url: str  # after redirects
    title: str
    text: str


Resolver = Callable[[str, int], list[str]]


def resolve(host: str, port: int) -> list[str]:
    try:
        found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError):
        raise PageUnavailable("This address could not be found. Check the URL.")
    return list(dict.fromkeys(str(item[4][0]) for item in found))


def is_public(address: str) -> bool:
    try:
        ip = ipaddress.ip_address(address.partition("%")[0])
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address):
        # These IPv6 forms can carry a private IPv4 address inside.
        inside = ip.ipv4_mapped or ip.sixtofour or (ip.teredo and ip.teredo[1])
        if inside or ip in ipaddress.ip_network("64:ff9b::/96"):
            return False
    return ip.is_global and not (ip.is_multicast or ip.is_reserved or ip.is_unspecified)


def check_url(url: str) -> tuple[str, str]:
    """Return (scheme, host) or refuse the URL."""
    try:
        parts = urlsplit(url.strip())
        port = parts.port
    except ValueError:
        raise PageBlocked("This is not a valid web address.")
    if parts.scheme not in PORTS or not parts.hostname:
        raise PageBlocked("Use a full public address that starts with https:// or http://.")
    if parts.username or parts.password:
        raise PageBlocked("Remove the username or password from this address.")
    if port not in (None, PORTS[parts.scheme]):
        raise PageBlocked("Only the normal web ports are allowed, so leave the port out of the address.")
    return parts.scheme, parts.hostname


def fetch_page(
    url: str,
    allowed_host: str | None = None,
    find: Resolver = resolve,
    transport: httpx.BaseTransport | None = None,
) -> Page:
    """GET one page. No cookies, no forms, no login, no scripts are run."""
    deadline = time.monotonic() + MAX_SECONDS
    url = url.strip()
    # trust_env=False: no proxy and no saved logins from this machine.
    with httpx.Client(timeout=6, follow_redirects=False, trust_env=False, transport=transport) as client:
        for _ in range(MAX_REDIRECTS + 1):
            scheme, host = check_url(url)
            if allowed_host and host != allowed_host:
                raise PageBlocked("The docs page moved to a site that is not on the list.")
            addresses = find(host, PORTS[scheme])
            if not addresses or not all(is_public(a) for a in addresses):
                raise PageBlocked(BLOCKED)
            client.cookies.clear()
            answer = _get(client, url, host, addresses[0], deadline)
            if isinstance(answer, Page):
                return answer
            url = urljoin(url, answer)
    raise PageUnavailable("This page redirects too many times.")


def _get(client: httpx.Client, url: str, host: str, address: str, deadline: float) -> Page | str:
    """Return the page, or the address it redirects to."""
    parts = urlsplit(url)
    request = client.build_request(
        "GET",
        httpx.URL(scheme=parts.scheme, host=address, path=parts.path or "/", query=parts.query.encode() or None),
        headers={
            "Host": host, "User-Agent": "Mozilla/5.0 (compatible; DefendIt/1.0)", "Accept": "text/html,text/plain",
            "Accept-Encoding": "gzip",
        },
        # Connect to the checked address, but verify the certificate for the real name.
        extensions={"sni_hostname": host},
    )  # fmt: skip
    assert request.url.host.strip("[]") == address
    try:
        response = client.send(request, stream=True)
        try:
            if response.is_redirect:
                return response.headers.get("location", "")
            if response.status_code != 200:
                raise PageUnavailable(f"This page answered with status {response.status_code}.")
            kind = response.headers.get("content-type", "").partition(";")[0].strip().lower()
            if kind not in ("text/html", "text/plain", "application/xhtml+xml"):
                raise PageUnavailable("This address is not a web page.")
            body = _read(response, deadline)
            text = body.decode(response.charset_encoding or "utf-8", errors="replace")
        finally:
            response.close()
    except (httpx.HTTPError, httpx.InvalidURL, LookupError, zlib.error):
        raise PageUnavailable("This page could not be reached.")
    title, readable = ("", _tidy(text)) if kind == "text/plain" else page_text(text)
    return Page(url, title, readable)


def _read(response: httpx.Response, deadline: float) -> bytes:
    """Read at most MAX_BYTES, counted before and after unpacking."""
    raw = b""
    for chunk in response.iter_raw():
        raw += chunk
        if time.monotonic() > deadline:
            raise PageUnavailable("This page took too long to load.")
        if len(raw) >= MAX_BYTES:
            break
    encoding = response.headers.get("content-encoding", "").strip().lower()
    if encoding in ("", "identity"):
        return raw[:MAX_BYTES]
    if encoding == "gzip":
        return zlib.decompressobj(31).decompress(raw, MAX_BYTES)
    raise PageUnavailable("This page uses an unknown format.")


_SKIP = {"script", "style", "noscript", "svg", "nav", "footer", "form", "template", "button", "select", "iframe", "head"}
_BLOCK = {"p", "div", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "br", "tr", "pre", "section", "article",
          "main", "header", "dt", "dd", "table", "blockquote"}  # fmt: skip


class _Reader(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.title = ""
        self._skipping: list[str] = []
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag == "body":  # some pages never close <head>
            self._skipping.clear()
        if tag in _SKIP:
            self._skipping.append(tag)
        if tag == "title" and not self.title:
            self._in_title = True
        if tag in _BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag in self._skipping:
            while self._skipping.pop() != tag:
                pass
        if tag in _BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self._skipping:
            self.parts.append(data)


def _tidy(text: str) -> str:
    lines = (" ".join(line.replace("¶", " ").split()) for line in text.split("\n"))
    return "\n".join(line for line in lines if line)


def page_text(html: str) -> tuple[str, str]:
    """(title, readable text). Menus, scripts and forms are left out."""
    reader = _Reader()
    reader.feed(html)
    reader.close()
    return " ".join(reader.title.split())[:200], _tidy("".join(reader.parts))
