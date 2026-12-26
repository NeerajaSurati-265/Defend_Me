CLEAR = (
    "The main idea is that the code keeps storage apart from the web layer, so I can test each part alone and "
    "change the database later without touching the routes."
)
PARTLY = "It keeps the storage code apart from the web layer."
GAP = "I don't know."


def start(client, project, role="backend", level="medium", **extra):
    body = {"project_id": project["id"], "role": role, "level": level, **extra}
    response = client.post("/api/sessions", json=body)
    assert response.status_code == 200, response.text
    return client.get(f"/api/sessions/{response.json()['id']}").json()


def answer(client, session_id, text):
    """Answer the current question of an interview."""
    question = client.get(f"/api/sessions/{session_id}").json()["current"]
    response = client.post(f"/api/sessions/questions/{question['id']}/answer", json={"text": text})
    assert response.status_code == 200, response.text
    return response.json()


def interview(client, project, answers=None, **options):
    """Run a full interview. `answers` maps a position to a text; the rest are clear."""
    session = start(client, project, **options)
    assert session["status"] == "active", session["error"]
    results = [answer(client, session["id"], (answers or {}).get(i, CLEAR)) for i in range(1, 11)]
    return session["id"], results
