"""The offline adapter has to produce the shapes the RAG engine expects."""
import importlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

offline_mod = importlib.import_module(
    "services.3_router_and_verifier.llm_adapters.offline_adapter"
)
OfflineLLMAdapter = offline_mod.OfflineLLMAdapter

ROUTER_PROMPT = 'You are a query router for an academic lecture assistant.\nReturn ONLY JSON: {{"route": "..."}}\nMessage: {q}'
QA_PROMPT = (
    "Answer the student's question using ONLY the provided context.\nContext:\n"
    "[Chunk 1]\nAttention weighs every token against every other token. Softmax turns the scores into weights.\n\n"
    "Student Question:\n{q}\n\nAnswer:"
)
VERIFY_PROMPT = (
    "You are a strict fact-checker.\nContext:\n{ctx}\n\nQuestion: {q}\n\nAnswer: {a}\n\nReturn ONLY JSON:"
)


def test_router_returns_parseable_json():
    reply = OfflineLLMAdapter().call_llm(ROUTER_PROMPT.format(q="What is attention?"))
    assert json.loads(reply) == {"route": "qa", "topic": ""}


def test_router_does_not_treat_this_as_a_greeting():
    reply = OfflineLLMAdapter().call_llm(
        ROUTER_PROMPT.format(q="What are the main concepts covered in this lecture?")
    )
    assert json.loads(reply)["route"] == "qa"


def test_router_detects_greetings_and_summary_requests():
    adapter = OfflineLLMAdapter()
    assert json.loads(adapter.call_llm(ROUTER_PROMPT.format(q="hello there")))["route"] == "out_of_scope"
    assert (
        json.loads(adapter.call_llm(ROUTER_PROMPT.format(q="summarize the whole lecture")))["route"]
        == "summarize_all"
    )
    assert (
        json.loads(adapter.call_llm(ROUTER_PROMPT.format(q="Summarize the key advantages")))["route"]
        == "summarize_topic"
    )


def test_answer_is_extracted_from_the_context():
    answer = OfflineLLMAdapter().call_llm(QA_PROMPT.format(q="How does attention weigh tokens?"))
    assert "Attention weighs every token" in answer
    assert "[Chunk" not in answer


def test_answer_declines_when_the_context_is_unrelated():
    answer = OfflineLLMAdapter().call_llm(
        QA_PROMPT.format(q="What is the weather forecast for tomorrow?")
    )
    assert "not available in the lecture" in answer.lower()


def test_verifier_grounds_an_answer_taken_from_the_context():
    reply = OfflineLLMAdapter().call_llm(
        VERIFY_PROMPT.format(
            ctx="attention weighs every token", q="q", a="attention weighs every token"
        )
    )
    parsed = json.loads(reply)
    assert parsed["grounded"] is True and parsed["score"] >= 7


def test_verifier_rejects_an_unsupported_answer():
    reply = OfflineLLMAdapter().call_llm(
        VERIFY_PROMPT.format(
            ctx="attention weighs every token", q="q", a="gradient descent minimises the loss"
        )
    )
    parsed = json.loads(reply)
    assert parsed["grounded"] is False and parsed["score"] < 7
