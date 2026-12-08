"""RAGEngine: routing, retrieval thresholds, answering and verification."""
import importlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

rag_mod = importlib.import_module("services.3_router_and_verifier.rag_engine")
orchestrator_mod = importlib.import_module(
    "services.3_router_and_verifier.llm_adapters.gemini_orchestrator"
)
RAGEngine = rag_mod.RAGEngine

POINTS = [
    SimpleNamespace(payload={"chunk_id": 1, "text": "Attention weighs every token."}, score=0.91),
    SimpleNamespace(payload={"chunk_id": 2, "text": "Softmax turns scores into weights."}, score=0.72),
]


class FakeQdrant:
    def __init__(self, points):
        self.points = points
        self.thresholds = []

    def search(self, collection_name, query_vector, limit=3, score_threshold=None):
        self.thresholds.append(score_threshold)
        return self.points[:limit]

    def scroll_all(self, collection_name, limit=100):
        return self.points


class FakeEmbedder:
    def __init__(self, backend):
        self.backend = backend

    def encode_query(self, query):
        return [0.0, 0.0]


class FakeMemory:
    def __init__(self, points, backend="gemini"):
        self.collection_name = "academic_lectures"
        self.embedder = FakeEmbedder(backend)
        self.qdrant = FakeQdrant(points)


class StubLLM:
    def __init__(self, route="qa", answer="Attention weighs every token.", grounded=True, score=9):
        self.route = route
        self.answer = answer
        self.grounded = grounded
        self.score = score

    def call_llm(self, prompt, **kwargs):
        lowered = prompt.lower()
        if '"route"' in prompt and "router" in lowered:
            return json.dumps({"route": self.route, "topic": ""})
        if "strict fact-checker" in lowered:
            return json.dumps({"grounded": self.grounded, "score": self.score})
        if "summarize" in lowered:
            return "summary of the lecture"
        return self.answer

    parse_json = staticmethod(orchestrator_mod.GeminiOrchestrator.parse_json)


def build(points=POINTS, backend="gemini", **llm_kwargs):
    memory = FakeMemory(points, backend=backend)
    engine = RAGEngine(memory_service=memory, llm=StubLLM(**llm_kwargs))
    return engine, memory


def test_threshold_follows_the_embedding_space():
    engine, memory = build(backend="gemini")
    engine.retrieve("attention")
    assert memory.qdrant.thresholds[-1] == pytest.approx(0.40)

    engine, memory = build(backend="lexical")
    engine.retrieve("attention")
    assert memory.qdrant.thresholds[-1] == pytest.approx(0.05)


def test_verified_answer_carries_its_sources():
    engine, _ = build()
    result = engine.ask("What is attention?")

    assert result["route"] == "qa"
    assert result["verified"] is True
    assert result["answer"] == "Attention weighs every token."
    assert result["sources"] == [1, 2]


def test_no_retrieved_chunks_means_not_available():
    engine, _ = build(points=[])
    result = engine.ask("What is attention?")

    assert result["answer"] == rag_mod.NOT_AVAILABLE
    assert result["verified"] is None
    assert result["sources"] == []


def test_ungrounded_answer_is_rejected():
    engine, _ = build(grounded=False, score=2)
    result = engine.ask("What is attention?")

    assert result["answer"] == rag_mod.NOT_AVAILABLE
    assert result["verified"] is False


def test_out_of_scope_question_never_reaches_retrieval():
    engine, memory = build(route="out_of_scope")
    result = engine.ask("hello")

    assert result["route"] == "out_of_scope"
    assert result["answer"] == rag_mod.OUT_OF_SCOPE
    assert memory.qdrant.thresholds == []


def test_summarize_all_reads_the_whole_index():
    engine, _ = build(route="summarize_all")
    result = engine.ask("summarize the whole lecture")

    assert result["route"] == "summarize_all"
    assert result["verified"] == "skipped (full lecture)"
    assert result["sources"] == ["all"]


def test_engine_without_memory_service_returns_nothing():
    engine = RAGEngine(memory_service=None, llm=StubLLM())
    assert engine.retrieve("attention") == []
    assert engine.get_all_chunks() == []
