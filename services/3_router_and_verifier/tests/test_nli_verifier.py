"""NLIVerifier: threshold handling and unparseable model output."""
import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

nli_mod = importlib.import_module("services.3_router_and_verifier.verifiers.nli_verifier")
NLIVerifier = nli_mod.NLIVerifier
orchestrator_mod = importlib.import_module(
    "services.3_router_and_verifier.llm_adapters.gemini_orchestrator"
)


class StubLLM:
    def __init__(self, reply):
        self.reply = reply

    def call_llm(self, prompt, **kwargs):
        return self.reply

    parse_json = staticmethod(orchestrator_mod.GeminiOrchestrator.parse_json)


def test_grounded_answer_above_threshold():
    verifier = NLIVerifier(StubLLM('{"grounded": true, "score": 9}'))
    assert verifier.verify("q", "a", "ctx")["grounded"] is True


def test_low_score_is_not_grounded_even_when_the_model_says_so():
    verifier = NLIVerifier(StubLLM('{"grounded": true, "score": 4}'))
    assert verifier.verify("q", "a", "ctx")["grounded"] is False


def test_unparseable_output_is_treated_as_not_grounded():
    verifier = NLIVerifier(StubLLM("I think it is fine, no json here"))
    result = verifier.verify("q", "a", "ctx")
    assert result["grounded"] is False
    assert result["unsupported_claims"] == ["verifier parse error"]
