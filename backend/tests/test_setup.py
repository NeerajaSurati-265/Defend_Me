import json

import pytest

from app.config import Settings, load_settings
from app.db import Database
from app.llm.base import LLMError, LLMRequest
from app.llm.fake import FakeProvider


def test_health_check(client):
    assert client.get("/api/health").json() == {"status": "ok", "mode": "fake"}


def test_unknown_api_path_is_a_json_404(client):
    response = client.get("/api/nope")
    assert response.status_code == 404
    assert response.json() == {"detail": "Not found."}


def test_each_mode_has_its_own_database(tmp_path):
    fake = Settings(data_dir=tmp_path)
    real = Settings(data_dir=tmp_path, provider="openai_compatible")
    sample = Settings(data_dir=tmp_path, sample_data=True)
    assert len({fake.db_path, real.db_path, sample.db_path}) == 3


def test_host_and_port_come_from_the_environment(monkeypatch):
    for name in ("HOST", "PORT"):
        monkeypatch.setenv(name, "")
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    assert (load_settings().host, load_settings().port) == ("127.0.0.1", 8002)
    monkeypatch.setenv("HOST", "0.0.0.0")
    monkeypatch.setenv("PORT", "9000")
    assert (load_settings().host, load_settings().port) == ("0.0.0.0", 9000)


def test_api_key_is_not_in_the_printed_settings():
    assert "very-private" not in repr(Settings(llm_api_key="very-private"))


def test_failed_transaction_changes_nothing(tmp_path):
    db = Database(tmp_path / "a.db")
    with pytest.raises(RuntimeError):
        with db.transaction() as c:
            c.insert("owners", id="x", name="X", created_at="now")
            raise RuntimeError
    assert db.one("SELECT * FROM owners WHERE id = 'x'") is None


def test_opening_a_database_twice_keeps_the_data(tmp_path):
    Database(tmp_path / "a.db").insert("owners", id="x", name="X", created_at="now")
    assert Database(tmp_path / "a.db").one("SELECT name FROM owners WHERE id = 'x'") == {"name": "X"}


def test_only_db_module_imports_the_database_driver():
    from app.config import ROOT

    users = [
        path.name
        for path in (ROOT / "backend" / "app").rglob("*.py")
        if "import sqlite3" in path.read_text()
    ]
    assert users == ["db.py"]


def test_fake_provider_answers_with_json():
    provider = FakeProvider()
    provider.handlers["hello"] = lambda request: {"ok": True}
    request = LLMRequest("hello", "", {}, {}, 100)
    assert json.loads(provider.complete(request, "").text) == {"ok": True}
    with pytest.raises(LLMError):
        provider.complete(LLMRequest("other", "", {}, {}, 100), "")
