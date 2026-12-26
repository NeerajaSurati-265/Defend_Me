import pytest

from app.growth.calculate import compare_areas, growth, sort_gaps, stage, to_improve
from app.report.counts import count_results

from .helpers import CLEAR, GAP, PARTLY, interview
from .repos import LARGE


@pytest.fixture
def project(client, github):
    github.files = dict(LARGE)
    return client.post("/api/projects", json={"repo_url": "https://github.com/demo/large"}).json()


def made(number, *verdicts, area="Code knowledge"):
    counts = count_results([{"area": area, "verdict": v} for v in verdicts])
    return {"id": number, "date": f"2027-01-0{number}", "counts": counts}


def test_no_trend_before_three_interviews():
    assert [stage(n) for n in range(5)] == ["none", "start", "too_few", "trend", "trend"]
    two = [made(1, "Gap"), made(2, "Clear")]
    assert growth(two, 8, [])["change"] is None
    assert growth([*two, made(3, "Clear", "Clear")], 8, [])["change"] == 2


def test_a_drop_is_shown_honestly():
    assert growth([made(1, "Clear"), made(2, "Clear"), made(3, "Gap")], 8, [])["change"] == -1


def test_areas_are_compared_in_counts():
    first = made(1, "Clear", "Gap", "Gap", "Partly clear")["counts"]["areas"]
    latest = made(2, "Clear", "Clear", "Clear", "Gap")["counts"]["areas"]
    assert compare_areas(first, latest)[0] == {
        "area": "Code knowledge", "first": {"clear": 1, "total": 4}, "latest": {"clear": 3, "total": 4}
    }  # fmt: skip


def test_how_much_to_improve():
    counts = count_results(
        [{"area": "Code knowledge", "verdict": "Clear"}] * 5
        + [{"area": "Design decisions", "verdict": "Partly clear"}] * 2
        + [{"area": "Problem solving", "verdict": "Gap"}] * 2
        + [{"area": "Tools and docs", "verdict": "Gap"}]
    )
    result = to_improve(counts, 8)
    assert (result["clear"], result["more_needed"]) == (5, 3)
    assert [a["area"] for a in result["areas_behind"]] == ["Problem solving", "Design decisions", "Tools and docs"]
    assert to_improve(counts, 4)["more_needed"] == 0


def test_each_gap_is_in_one_group():
    gaps = [{"status": "open", "keeps_coming_back": True}, {"status": "open", "keeps_coming_back": False}, {"status": "fixed", "keeps_coming_back": True}]
    assert {k: len(v) for k, v in sort_gaps(gaps).items()} == {"fixed": 1, "keep_coming_back": 1, "open": 1}


def test_empty_growth_page(client, project):
    page = client.get(f"/api/projects/{project['id']}/growth").json()
    assert page["stage"] == "none" and page["interviews"] == [] and page["to_improve"] is None
    assert client.get("/api/growth").json() is None


def test_growth_from_first_to_latest(client, project):
    interview(client, project, {1: PARTLY, 4: GAP, 5: GAP})
    url = f"/api/projects/{project['id']}/growth"
    page = client.get(url).json()
    assert page["stage"] == "start" and page["walkthrough"]["latest"] is None
    interview(client, project, {4: PARTLY})
    interview(client, project)
    page = client.get(url).json()
    assert [i["clear"] for i in page["interviews"]] == [7, 9, 10]
    assert page["stage"] == "trend" and page["change"] == 3
    assert page["walkthrough"]["first"]["text"] == PARTLY and page["walkthrough"]["latest"]["text"] == CLEAR
    assert client.get("/api/growth").json() == page


def test_only_the_same_role_and_level_is_compared(client, project):
    interview(client, project)
    interview(client, project, {i: GAP for i in range(1, 11)}, level="high")
    url = f"/api/projects/{project['id']}/growth"
    assert client.get(url).json()["level"] == "high"  # the latest kind opens first
    medium = client.get(f"{url}?role=backend&level=medium").json()
    assert len(medium["interviews"]) == 1 and medium["interviews"][0]["clear"] == 10
    assert {(c["level"], c["interviews"]) for c in medium["choices"]} == {("medium", 1), ("high", 1)}


def test_unfinished_interviews_do_not_count(client, project):
    from .helpers import answer, start

    session = start(client, project)
    answer(client, session["id"], GAP)
    assert client.get(f"/api/projects/{project['id']}/growth").json()["interviews"] == []


def test_target_is_saved_for_each_role_and_level(client, project):
    interview(client, project, {4: GAP, 5: GAP})
    url = f"/api/projects/{project['id']}"
    body = {"role": "backend", "level": "medium", "target": 10}
    assert client.get(f"{url}/growth").json()["target"] == 8
    assert client.put(f"{url}/target", json=body).json()["to_improve"]["more_needed"] == 2
    assert client.get(f"{url}/growth").json()["target"] == 10
    assert client.get(f"{url}/growth?role=ai&level=simple").json()["target"] == 8
    assert client.put(f"{url}/target", json=body | {"target": 11}).status_code == 400


def test_growth_makes_no_ai_calls(app, client, project):
    interview(client, project)
    before = app.state.db.one("SELECT COUNT(*) AS n FROM llm_usage")
    client.get(f"/api/projects/{project['id']}/growth")
    client.get("/api/growth")
    assert app.state.db.one("SELECT COUNT(*) AS n FROM llm_usage") == before


def test_growth_and_gaps_belong_to_one_owner(client, other_client, project):
    interview(client, project, {4: GAP})
    url = f"/api/projects/{project['id']}"
    assert other_client.get(f"{url}/growth").status_code == 404
    assert other_client.put(f"{url}/target", json={"role": "ai", "level": "high", "target": 5}).status_code == 404
    assert other_client.get("/api/growth").json() is None
    assert other_client.get("/api/gaps").json() == []
    assert len(client.get("/api/gaps").json()) == 1
