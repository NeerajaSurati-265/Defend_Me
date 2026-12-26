import gzip

import httpx
import pytest

from app.live import fetch
from app.live.fetch import Page, PageBlocked, PageUnavailable, fetch_page, is_public, page_text

PUBLIC = "93.184.216.34"
HTML = {"content-type": "text/html; charset=utf-8"}


def web(routes, seen=None):
    """`routes` maps 'host/path' to a response."""

    def handle(request):
        if seen is not None:
            seen.append(request)
        answer = routes[request.headers["host"] + request.url.path]
        if answer.is_closed:  # httpx has read it already; send it as a stream, like a real server
            headers = {k: v for k, v in answer.headers.items() if k != "content-length"}
            answer = httpx.Response(answer.status_code, headers=headers, stream=httpx.ByteStream(answer.content))
        return answer

    return httpx.MockTransport(handle)


def dns(**hosts):
    return lambda host, port: hosts.get(host.replace(".", "_"), [PUBLIC])


@pytest.mark.parametrize("url", [
    "http://localhost/", "http://localhost:8002/api/health", "https://127.0.0.1/", "http://[::1]/", "http://0.0.0.0/",
    "http://10.0.0.5/", "http://192.168.1.1/", "http://172.16.0.1/", "http://169.254.169.254/latest/meta-data/",
    "http://100.64.0.1/", "http://2130706433/", "http://0x7f000001/", "http://127.1/", "http://[::ffff:127.0.0.1]/",
    "http://[fd00::1]/", "http://[64:ff9b::7f00:1]/", "file:///etc/passwd", "ftp://example.com/", "gopher://example.com/",
    "http://user:pass@example.com/", "http://example.com:22/", "http://example.com:99999/", "//example.com", "example.com", "",
])  # fmt: skip
def test_private_and_odd_addresses_are_refused(url):
    seen = []
    with pytest.raises((PageBlocked, PageUnavailable)):
        fetch_page(url, transport=web({}, seen))
    assert seen == []  # nothing was ever sent


@pytest.mark.parametrize("address", [
    "127.0.0.1", "10.1.2.3", "169.254.169.254", "::1", "fe80::1%eth0", "fc00::1", "::ffff:10.0.0.1", "2002:7f00:1::",
    "224.0.0.1", "255.255.255.255", "0.0.0.0", "192.0.2.1", "not an ip",
])  # fmt: skip
def test_non_public_ips(address):
    assert not is_public(address)


def test_public_ips():
    assert is_public(PUBLIC) and is_public("2606:4700:4700::1111")


def test_a_name_that_points_inside_is_refused():
    with pytest.raises(PageBlocked):
        fetch_page("https://evil.com/", find=dns(evil_com=["127.0.0.1"]), transport=web({}))
    with pytest.raises(PageBlocked):  # one private address among public ones is enough to refuse
        fetch_page("https://evil.com/", find=dns(evil_com=[PUBLIC, "10.0.0.1"]), transport=web({}))


def test_connects_to_the_address_that_was_checked():
    """A second DNS lookup could give another answer, so there must not be one."""
    seen, lookups = [], []

    def find(host, port):
        lookups.append(host)
        return [PUBLIC]

    fetch_page("https://app.com/x?q=1", find=find, transport=web({"app.com/x": httpx.Response(200, headers=HTML, text="hi")}, seen))
    assert lookups == ["app.com"]
    request = seen[0]
    assert request.url.host == PUBLIC and request.headers["host"] == "app.com" and request.url.query == b"q=1"
    assert request.extensions["sni_hostname"] == "app.com"  # the certificate is checked for the real name
    assert request.method == "GET" and "cookie" not in request.headers and "authorization" not in request.headers


@pytest.mark.parametrize("target", ["http://127.0.0.1/", "http://inside.com/", "file:///etc/passwd", "http://localhost:6379/"])
def test_redirects_are_checked_too(target):
    routes = {"app.com/": httpx.Response(302, headers={"location": target})}
    with pytest.raises((PageBlocked, PageUnavailable)):
        fetch_page("https://app.com/", find=lambda h, p: ["10.0.0.1"] if h == "inside.com" else fetch.resolve(h, p) if h != "app.com" else [PUBLIC],
                   transport=web(routes))  # fmt: skip


def test_redirects_work_but_have_a_limit():
    routes = {
        "app.com/": httpx.Response(301, headers={"location": "/home"}),
        "app.com/home": httpx.Response(200, headers=HTML, text="<title>Home</title><p>Welcome"),
        "loop.com/": httpx.Response(302, headers={"location": "/"}),
    }
    page = fetch_page("https://app.com", find=dns(), transport=web(routes))
    assert (page.url, page.title, page.text) == ("https://app.com/home", "Home", "Welcome")
    with pytest.raises(PageUnavailable):
        fetch_page("https://loop.com/", find=dns(), transport=web(routes))


def test_docs_can_not_leave_their_site():
    routes = {"docs.com/": httpx.Response(302, headers={"location": "https://other.com/"})}
    with pytest.raises(PageBlocked):
        fetch_page("https://docs.com/", "docs.com", find=dns(), transport=web(routes))


def test_size_is_limited_before_and_after_unpacking(monkeypatch):
    monkeypatch.setattr(fetch, "MAX_BYTES", 1_000)
    bomb = gzip.compress(b"a" * 5_000_000)[:1_000_000]
    routes = {
        "big.com/": httpx.Response(200, headers=HTML, content=b"b" * 50_000),
        "bomb.com/": httpx.Response(200, headers=HTML | {"content-encoding": "gzip"}, stream=httpx.ByteStream(bomb)),
    }
    for host in ("big.com", "bomb.com"):
        assert len(fetch_page(f"https://{host}/", find=dns(), transport=web(routes)).text) == 1_000


def test_slow_pages_and_other_files_are_refused(monkeypatch):
    pdf = {"app.com/": httpx.Response(200, headers={"content-type": "application/pdf"}, content=b"%PDF")}
    with pytest.raises(PageUnavailable):
        fetch_page("https://app.com/", find=dns(), transport=web(pdf))
    monkeypatch.setattr(fetch, "MAX_SECONDS", -1)
    slow = {"app.com/": httpx.Response(200, headers=HTML, text="late")}
    with pytest.raises(PageUnavailable, match="too long"):
        fetch_page("https://app.com/", find=dns(), transport=web(slow))


def test_only_readable_text_is_kept():
    html = """<html><head><title> My  App </title><style>x{}</style></head><body><nav>Menu</nav><h1>Notes</h1>
    <script>steal()</script><form>Login <input></form><p>Save &amp; find <b>notes</b></p></body></html>"""
    assert page_text(html) == ("My App", "Notes\nSave & find notes")


# In the app

REPO = "https://github.com/demo/notes"
LONG = "This app keeps notes. Contact me at someone@example.com. " + "It finds them again by meaning. " * 20


def test_live_page_is_context_for_questions(app, client, web):
    from .helpers import start

    web.pages["https://notes.example.com"] = Page("https://notes.example.com", "Notes", LONG)
    project = client.post("/api/projects", json={"repo_url": REPO, "live_url": "https://notes.example.com"}).json()
    assert project["live_url"] == "https://notes.example.com" and project["live_note"] is None
    assert "live_text" not in project

    provider, sent = app.state.sessions.llm.provider, []
    complete = provider.complete
    provider.complete = lambda request, prompt: sent.append((request.purpose, prompt.user)) or complete(request, prompt)
    start(client, project)
    prompt = next(text for purpose, text in sent if purpose == "generate")
    assert "<<DATA live_page" in prompt and "finds them again" in prompt and "someone@example.com" not in prompt


def test_little_text_or_a_broken_page_continues_with_the_repo(client, web):
    web.pages["https://spa.example.com"] = Page("https://spa.example.com", "App", "Loading...")
    for url, words in (("https://spa.example.com", "little readable text"), ("https://down.example.com", "could not be reached")):
        project = client.post("/api/projects", json={"repo_url": REPO, "live_url": url})
        assert project.status_code == 200 and words in project.json()["live_note"]


def test_a_blocked_live_url_is_an_error(settings, github):
    """Uses the real fetcher. Nothing may connect, and the repo is not downloaded."""
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app(settings, fetch=github)) as client:
        for url in ("http://localhost:8002/", "http://127.0.0.1/", "http://169.254.169.254/latest"):
            response = client.post("/api/projects", json={"repo_url": REPO, "live_url": url})
            assert response.status_code == 400, url
        assert github.full_reads == 0 and client.get("/api/projects").json() == []


def test_an_empty_live_url_removes_the_old_one(client, web):
    web.pages["https://notes.example.com"] = Page("https://notes.example.com", "Notes", LONG)
    client.post("/api/projects", json={"repo_url": REPO, "live_url": "https://notes.example.com"})
    assert client.post("/api/projects", json={"repo_url": REPO}).json()["live_url"] is None
