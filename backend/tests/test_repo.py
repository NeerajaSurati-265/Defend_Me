import io

import httpx
import pytest

from app.errors import UserError
from app.repo import fetch as fetch_module
from app.repo.fetch import fetch_repo, read_archive
from app.repo.filter import decode, skip_path
from app.repo.map import classify
from app.repo.mask import mask
from app.repo.url import parse_repo_url

from .repos import COMMIT_A, COMMIT_B, DEMO, FAKE_KEY, archive


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/Owner/My.Repo_1",
        "https://github.com/owner/my.repo_1/",
        " https://github.com/owner/my.repo_1.git ",
    ],
)
def test_good_repo_urls_become_one_spelling(url):
    assert parse_repo_url(url).url == "https://github.com/owner/my.repo_1"


@pytest.mark.parametrize(
    "url",
    [
        "",
        "http://github.com/a/b",
        "https://github.com/a",
        "https://github.com/a/b/tree/main",
        "https://github.com/a/..",
        "https://github.com/a/b?x=1",
        "https://github.com/a/b#x",
        "https://github.com:443/a/b",
        "https://github.com@evil.com/a/b",
        "https://user@github.com/a/b",
        "https://github.com.evil.com/a/b",
        "https://evil.com/https://github.com/a/b",
        "https://www.github.com/a/b",
        "https://gitlab.com/a/b",
        "https://github.com/a/b\nhttps://evil.com",
        "https://github.com/a/b%2e%2e",
        "file:///etc/passwd",
        "git@github.com:a/b.git",
    ],
)
def test_other_urls_are_refused(url):
    with pytest.raises(UserError):
        parse_repo_url(url)


@pytest.mark.parametrize(
    "path, reason",
    [
        ("node_modules/a/b.js", "dependencies and build output"),
        ("web/dist/app.js", "dependencies and build output"),
        ("package-lock.json", "lock files"),
        (".env", "possible secrets"),
        ("config/.env.production", "possible secrets"),
        ("deploy/server.pem", "possible secrets"),
        ("aws/credentials", "possible secrets"),
        ("service-account-prod.json", "possible secrets"),
        ("logo.png", "images, data and other files"),
        ("jquery.min.js", "empty, too large or minified"),
        ("app/main.py", None),
        (".env.example", None),
        ("Dockerfile", None),
    ],
)
def test_filter(path, reason):
    assert skip_path(path, 100) == reason


def test_big_and_binary_files_are_skipped():
    assert skip_path("a.py", 10_000_000) == "empty, too large or minified"
    assert decode(b"a\0b") is None
    assert decode(b"\xff\xfe\xfa") is None
    assert decode(b"x" * 5000) is None


@pytest.mark.parametrize(
    "secret",
    [
        FAKE_KEY,
        "AKIA" + "ABCDEFGH12345678",
        "ghp_" + "a1B2" * 9,
        "sk-proj-" + "a1B2" * 9,
        "AIza" + "a1B2c" * 7,
        "neeraja.test@example.com",
        "+91 98765 43210",
        "9876543210",
    ],
)
def test_mask_hides_keys_and_personal_data(secret):
    assert secret not in mask(f"value {secret} here")


@pytest.mark.parametrize(
    "line",
    [
        'password = "hunter22222"',
        "'apiKey': 'abc123def456'",
        "SECRET_TOKEN=abc123def456",
        "postgres://admin:abc123def456@db.example.com/x",
    ],
)
def test_mask_hides_values_by_their_name(line):
    masked = mask(line)
    assert "hunter22222" not in masked and "abc123def456" not in masked
    assert "[hidden" in masked


def test_mask_keeps_line_numbers():
    text = "one\n-----BEGIN RSA PRIVATE KEY-----\nabc\ndef\n-----END RSA PRIVATE KEY-----\nlast\n"
    masked = mask(text)
    assert "abc" not in masked
    assert masked.split("\n").index("last") == text.split("\n").index("last")


@pytest.mark.parametrize(
    "line",
    [
        'token = os.environ["API_TOKEN"]',
        "max_tokens = 1500",
        "def read_token(request):",
        "@app.get('/notes')",
        "created = 1700000000",
        'password = ""',
    ],
)
def test_mask_leaves_normal_code_alone(line):
    assert mask(line) == line


def test_classify():
    assert classify("app/main.py") == "entry"
    assert classify("app/search.py") == "core"
    assert classify("requirements.txt") == "config"
    assert classify("tests/test_x.py") == "test"
    assert classify("web/src/a.test.ts") == "test"
    assert classify("README.md") == "docs"


def test_links_are_not_followed():
    data = archive({"app/main.py": "x = 1\n"}, links={"app/passwd.py": "/etc/passwd"})
    assert list(read_archive(io.BytesIO(data), None).files) == ["app/main.py"]


def test_archive_limits(monkeypatch):
    monkeypatch.setattr(fetch_module, "MAX_FILES", 2)
    with pytest.raises(UserError, match="more than 2 files"):
        read_archive(io.BytesIO(archive({f"{i}.py": "x" for i in range(3)})), None)
    monkeypatch.setattr(fetch_module, "MAX_FILES", 100)
    monkeypatch.setattr(fetch_module, "MAX_UNPACKED_BYTES", 1000)
    with pytest.raises(UserError, match="too large"):
        read_archive(io.BytesIO(archive({"big.csv": "0" * 5000})), None)


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_fetch_asks_only_github_and_does_not_follow_redirects():
    asked = []

    def handler(request):
        asked.append(str(request.url))
        return httpx.Response(302, headers={"location": "http://localhost/"})

    with pytest.raises(UserError, match="302"):
        fetch_repo(parse_repo_url("https://github.com/a/b"), None, _client(handler))
    assert asked == ["https://codeload.github.com/a/b/tar.gz/HEAD"]


def test_fetch_errors_are_clear(monkeypatch):
    repo = parse_repo_url("https://github.com/a/b")
    with pytest.raises(UserError, match="can't find"):
        fetch_repo(repo, None, _client(lambda r: httpx.Response(404)))
    with pytest.raises(UserError, match="could not be read"):
        fetch_repo(repo, None, _client(lambda r: httpx.Response(200, content=b"not an archive")))
    monkeypatch.setattr(fetch_module, "MAX_DOWNLOAD_BYTES", 100)
    with pytest.raises(UserError, match="too large"):
        fetch_repo(repo, None, _client(lambda r: httpx.Response(200, content=archive(DEMO))))


def test_fetch_reads_the_archive():
    client = _client(lambda r: httpx.Response(200, content=archive(DEMO)))
    result = fetch_repo(parse_repo_url("https://github.com/a/b"), None, client)
    assert result.commit == COMMIT_A
    assert "app/main.py" in result.files and ".env" not in result.files


def test_open_project_shows_a_filtered_map(client, project):
    paths = [f["path"] for f in project["file_map"]["files"]]
    assert paths[0] == "app/main.py"
    assert ".env" not in paths and "node_modules/x/index.js" not in paths
    assert project["file_map"]["skipped"]["possible secrets"] == 1
    assert project["file_map"]["languages"] == ["Python"]
    assert client.get(f"/api/projects/{project['id']}").json() == project


def test_secret_in_code_is_masked_before_it_is_saved(app, project):
    files = app.state.projects.files("local", project["id"])
    assert FAKE_KEY not in str(files)
    assert "[hidden" in files["app/store.py"]
    assert FAKE_KEY.encode() not in app.state.settings.db_path.read_bytes()


def test_same_commit_uses_the_saved_map_and_a_new_commit_updates_it(client, github, project):
    url = {"repo_url": "https://github.com/Demo/Notes"}
    assert client.post("/api/projects", json=url).json()["id"] == project["id"]
    assert github.full_reads == 1

    github.commit = COMMIT_B
    github.files = {"new.py": "x = 1\n"}
    updated = client.post("/api/projects", json=url).json()
    assert updated["id"] == project["id"]
    assert [f["path"] for f in updated["file_map"]["files"]] == ["new.py"]
    assert len(client.get("/api/projects").json()) == 1


def test_bad_url_gives_a_clear_message(client):
    response = client.post("/api/projects", json={"repo_url": "http://localhost:8002"})
    assert response.status_code == 400
    assert "https://github.com/owner/repo" in response.json()["detail"]


def test_projects_belong_to_one_owner(client, other_client, project):
    assert other_client.get("/api/projects").json() == []
    assert other_client.get(f"/api/projects/{project['id']}").status_code == 404
    copy = other_client.post("/api/projects", json={"repo_url": project["repo_url"]}).json()
    assert copy["id"] != project["id"]
    assert len(client.get("/api/projects").json()) == 1
