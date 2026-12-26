import socket

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

from .repos import FakeGitHub, FakeWeb


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Tests must never reach the internet. Any real connection fails loudly."""

    def blocked(self, address, *args):
        raise AssertionError(f"A test tried to connect to {address}")

    monkeypatch.setattr(socket.socket, "connect", blocked)


@pytest.fixture
def settings(tmp_path):
    return Settings(data_dir=tmp_path / "data", frontend_dir=tmp_path / "no-frontend")


@pytest.fixture
def github():
    return FakeGitHub()


@pytest.fixture
def web():
    return FakeWeb()


@pytest.fixture
def app(settings, github, web):
    return create_app(settings, fetch=github, read_page=web)


@pytest.fixture
def client(app):
    with TestClient(app) as client:
        yield client


@pytest.fixture
def other_client(app):
    """The same app, used by a second owner. Only one of the two may send requests at a time."""
    from app.api.owner import current_owner

    app.state.db.insert("owners", id="other", name="Other", created_at="now")

    class OtherOwner(TestClient):
        def request(self, *args, **kwargs):
            app.dependency_overrides[current_owner] = lambda: "other"
            try:
                return super().request(*args, **kwargs)
            finally:
                app.dependency_overrides.clear()

    with OtherOwner(app) as client:
        yield client


@pytest.fixture
def project(client):
    response = client.post("/api/projects", json={"repo_url": "https://github.com/demo/notes"})
    assert response.status_code == 200, response.text
    return response.json()
