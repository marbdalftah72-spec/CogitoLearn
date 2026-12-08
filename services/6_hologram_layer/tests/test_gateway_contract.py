"""اختبار العقد مع gateway الخدمة 5 من غير مفتاح LLM.

بيشغّل سيرفر وهمي بيرد بنفس شكل رد /rag/chat الحقيقي، وبيتأكد إن
RAGClient بيبعت الطلب الصح وبيقرا الرد صح.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from hologram.rag_client import RAGClient

REAL_SHAPE = {
    "route": "qa",
    "answer": "Attention is fully parallel over positions.",
    "verified": True,
    "sources": [3, 1, 2],
    "source_details": [{"chunk_id": 3, "lecture_id": "lec1", "score": 0.91}],
    "abstained": False,
    "abstain_reason": None,
    "cached": False,
}


class Handler(BaseHTTPRequestHandler):
    received = {}

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        Handler.received["body"] = json.loads(self.rfile.read(length) or b"{}")
        Handler.received["path"] = self.path
        payload = json.dumps(REAL_SHAPE).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        payload = json.dumps({"status": "ok", "service": "cogitolearn-gateway"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def stub_gateway():
    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield "http://127.0.0.1:" + str(server.server_port)
    server.shutdown()


def test_client_sends_the_gateway_request_shape(stub_gateway):
    client = RAGClient(base_url=stub_gateway)
    client.ask("what is attention?", lecture_id="lec1")
    assert Handler.received["path"] == "/rag/chat"
    assert Handler.received["body"] == {"question": "what is attention?", "lecture_id": "lec1"}


def test_client_parses_the_gateway_response(stub_gateway):
    answer = RAGClient(base_url=stub_gateway).ask("what is attention?", lecture_id="lec1")
    assert answer.answer.startswith("Attention is fully parallel")
    assert answer.sources == [3, 1, 2]
    assert answer.source_details[0]["chunk_id"] == 3
    assert answer.verified is True
    assert answer.abstained is False
    assert answer.latency_ms is not None


def test_health_hits_the_gateway_health_route(stub_gateway):
    assert RAGClient(base_url=stub_gateway).health()["status"] == "ok"
