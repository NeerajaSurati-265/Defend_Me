import socket

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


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
def app(settings):
    return create_app(settings)


@pytest.fixture
def client(app):
    with TestClient(app) as client:
        yield client
