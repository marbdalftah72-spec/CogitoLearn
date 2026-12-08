"""AdaptiveRouter: the LLM route wins, the keyword fallback must still be sane."""
import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

router_mod = importlib.import_module("services.3_router_and_verifier.routers.adaptive_router")
AdaptiveRouter = router_mod.AdaptiveRouter


class StubLLM:
    """Returns a fixed reply, so parse_json either succeeds or falls back."""

    def __init__(self, reply: str = ""):
        self.reply = reply
        self.prompts = []

    def call_llm(self, prompt, **kwargs):
        self.prompts.append(prompt)
        return self.reply

    parse_json = staticmethod(router_mod.GeminiOrchestrator.parse_json)


def test_llm_decision_is_used_when_it_parses():
    router = AdaptiveRouter(StubLLM('{"route": "summarize_all", "topic": ""}'))
    assert router.route_query("anything")["route"] == "summarize_all"


def test_unknown_route_from_the_llm_falls_back():
    router = AdaptiveRouter(StubLLM('{"route": "banana", "topic": ""}'))
    assert router.route_query("What is attention?")["route"] == "qa"


def test_fallback_does_not_read_this_as_a_greeting():
    router = AdaptiveRouter(StubLLM(""))
    assert router.route_query("What are the main concepts covered in this lecture?")["route"] == "qa"


def test_fallback_routes_greetings_summaries_and_questions():
    router = AdaptiveRouter(StubLLM(""))
    assert router.route_query("hello there")["route"] == "out_of_scope"
    assert router.route_query("summarize the whole lecture")["route"] == "summarize_all"
    assert router.route_query("Summarize the key advantages")["route"] == "summarize_topic"
    assert router.route_query("What does multi-head attention do?")["route"] == "qa"


def test_router_sends_the_question_to_the_model():
    llm = StubLLM('{"route": "qa", "topic": ""}')
    AdaptiveRouter(llm).route_query("What is attention?")
    assert "What is attention?" in llm.prompts[0]
