"""End-to-end wiring: an uploaded lecture must feed the pedagogy endpoints.

This is the regression guard for the dict-vs-EvidenceSpan mismatch that made
/pedagogy/generate-quiz fail with a 500 straight after an upload.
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


def test_uploaded_lecture_feeds_the_quiz_endpoints(client):
    with open(FIXTURE, "rb") as handle:
        upload = client.post(
            "/ingestion/upload",
            files={"file": ("sample_lecture.txt", handle, "text/plain")},
            data={"course_id": "NLP_101"},
        )
    assert upload.status_code == 200, upload.text
    lecture_id = upload.json()["lecture_id"]

    quiz = client.post("/pedagogy/generate-quiz", json={"lecture_id": lecture_id})

    assert quiz.status_code == 200, quiz.text
    body = quiz.json()
    assert body["mcqs_by_bloom"], "no questions generated"
    level = next(iter(body["mcqs_by_bloom"]))
    question = body["mcqs_by_bloom"][level][0]

    feedback = client.post(
        "/pedagogy/submit-mcq",
        json={
            "student_id": "stu_wiring",
            "question": question,
            "selected_option_id": question["options"][0]["option_id"],
        },
    )

    assert feedback.status_code == 200, feedback.text
    assert 0.0 <= feedback.json()["updated_mastery"] <= 1.0


def test_quiz_for_an_unknown_lecture_is_a_404(client):
    response = client.post("/pedagogy/generate-quiz", json={"lecture_id": "no-such-lecture"})
    assert response.status_code == 404
