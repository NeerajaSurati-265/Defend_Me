from dataclasses import replace

from fastapi.testclient import TestClient

from app.main import create_app


def test_sample_data_is_labelled_and_kept_apart(settings, client, project):
    sample = create_app(replace(settings, sample_data=True))
    with TestClient(sample) as other:
        assert other.get("/api/health").json()["mode"] == "sample"
        assert len(other.get("/api/history").json()) == 3
        assert all("defend-it-sample" in item["project_name"] for item in other.get("/api/history").json())
        growth = other.get("/api/growth").json()
        assert growth["stage"] == "trend" and growth["walkthrough"]["first"]["text"].startswith("Sample answer")
    assert client.get("/api/history").json() == []  # nothing leaked into the other database


def test_sample_data_is_only_added_once(settings):
    sample = replace(settings, sample_data=True)
    create_app(sample)
    with TestClient(create_app(sample)) as client:
        assert len(client.get("/api/history").json()) == 3
