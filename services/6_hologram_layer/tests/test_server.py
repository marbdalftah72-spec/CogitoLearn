import os

os.environ.setdefault("HOLOGRAM_MOCK", "1")
os.environ.setdefault("HOLOGRAM_LOG", "/tmp/hologram-test-log.jsonl")

from fastapi.testclient import TestClient  # noqa: E402

from hologram.server import app  # noqa: E402

client = TestClient(app)


def test_health_reports_mock_mode():
    data = client.get("/api/health").json()
    assert data["hologram"] == "ok"
    assert data["mock"] is True


def test_ask_returns_an_answer_with_sources():
    res = client.post("/api/ask", json={"question": "اشرح الattention", "lecture_id": "default"})
    assert res.status_code == 200
    body = res.json()
    assert body["answer"]
    assert body["sources"]


def test_state_reflects_the_last_event():
    client.post("/api/ask", json={"question": "اشرح الattention"})
    state = client.get("/api/state").json()
    assert state["state"] == "idle"
    assert state["question"] == "اشرح الattention"


def test_pyramid_endpoint_returns_a_cut_plan():
    body = client.get("/api/pyramid", params={"width": 240, "height": 160}).json()
    assert body["plan"]["base_side"] == 80.0
    assert "45" in body["cut_plan"]


def test_index_lists_the_five_parts():
    html = client.get("/").text
    assert "الصوت والمحادثة" in html
    assert "الشاشة والهرم" in html
