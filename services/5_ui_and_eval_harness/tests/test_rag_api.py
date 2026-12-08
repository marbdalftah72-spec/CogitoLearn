"""API level guard for the /rag/chat 500 regression.

Runs with every provider key removed, so it exercises the offline path and can
never touch the network.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
HARNESS = Path(__file__).resolve().parents[1]
for path in (str(ROOT), str(HARNESS)):
    if path not in sys.path:
        sys.path.insert(0, path)

from fastapi.testclient import TestClient  # noqa: E402

import server  # noqa: E402

FIXTURE = ROOT / "data" / "raw_lectures" / "sample_lecture.txt"


@pytest.fixture(autouse=True)
def no_provider_keys(monkeypatch):
    for name in (
        "GEMINI_API_KEY",
        "GOOGLE_API_KEY",
        "GROQ_API_KEY",
        "LLM_API_KEY",
        "OPENAI_API_KEY",
        "STRICT_PROVIDER",
    ):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture()
def client():
    return TestClient(server.app)


def test_health_reports_the_llm_mode(client):
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["llm_mode"] in {"gemini", "openai_compat", "offline"}


def test_index_endpoint_reports_counts(client):
    body = client.get("/rag/index").json()
    assert isinstance(body["chunks"], int)
    assert isinstance(body["lectures"], list)


def test_upload_then_chat_answers_instead_of_500(client):
    with open(FIXTURE, "rb") as handle:
        upload = client.post(
            "/ingestion/upload",
            files={"file": ("sample_lecture.txt", handle, "text/plain")},
            data={"course_id": "NLP_101"},
        )
    assert upload.status_code == 200
    assert upload.json()["indexed_chunks"] > 0

    chat = client.post("/rag/chat", json={"question": "What does multi-head attention do?"})

    assert chat.status_code == 200, chat.text
    body = chat.json()
    assert body["route"] in {"qa", "summarize_topic", "summarize_all", "out_of_scope"}
    assert isinstance(body["answer"], str) and body["answer"]


def test_chat_does_not_return_500_on_an_empty_index(client):
    response = client.post("/rag/chat", json={"question": "What is the weather tomorrow?"})
    assert response.status_code == 200


def test_chat_forwards_the_lecture_to_retrieval(client, monkeypatch):
    from api_routes import rag_router

    seen = {}

    class StubEngine:
        def answer_query(self, question, lecture_id="default"):
            seen["lecture_id"] = lecture_id
            return {
                "route": "qa",
                "answer": "scoped answer",
                "verified": True,
                "sources": [1],
                "source_details": [
                    {"lecture_id": lecture_id, "chunk_id": 1, "score": 1.0, "snippet": "x"}
                ],
                "abstained": False,
                "abstain_reason": None,
            }

    monkeypatch.setattr(rag_router, "rag_engine", StubEngine())

    response = client.post(
        "/rag/chat", json={"question": "scoping probe 8f2c", "lecture_id": "lec_x"}
    )

    assert response.status_code == 200, response.text
    assert seen["lecture_id"] == "lec_x"
    body = response.json()
    assert body["source_details"][0]["lecture_id"] == "lec_x"
    assert body["abstained"] is False
