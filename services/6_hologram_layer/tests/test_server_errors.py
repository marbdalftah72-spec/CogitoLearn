import os

os.environ.setdefault("HOLOGRAM_MOCK", "1")
os.environ.setdefault("HOLOGRAM_LOG", "/tmp/hologram-test-log2.jsonl")

from fastapi.testclient import TestClient

from hologram import server
from hologram.rag_client import RAGClient

client = TestClient(server.app, raise_server_exceptions=False)


def test_dead_gateway_returns_503_with_a_clear_message():
    dead = RAGClient(base_url="http://127.0.0.1:9", timeout=0.3, retries=0)
    original = server.session.client
    server.session.client = dead
    try:
        res = client.post("/api/ask", json={"question": "test"})
    finally:
        server.session.client = original
    assert res.status_code == 503
    assert "127.0.0.1:9" in res.json()["detail"]
