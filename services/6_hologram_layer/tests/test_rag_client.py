import pytest

from hologram.rag_client import GatewayUnavailable, RAGClient


def test_mock_answers_a_grounded_question():
    client = RAGClient(mock=True)
    answer = client.ask("اشرح الattention")
    assert "Attention" in answer.answer
    assert answer.abstained is False
    assert answer.sources
    assert answer.provider == "mock"
    assert answer.latency_ms is not None


def test_mock_abstains_when_there_is_no_evidence():
    client = RAGClient(mock=True)
    answer = client.ask("مين فاز في ماتش امبارح؟")
    assert answer.abstained is True
    assert answer.abstain_reason == "no_evidence"
    assert answer.sources == []


def test_unreachable_gateway_raises_a_clear_error():
    client = RAGClient(base_url="http://127.0.0.1:9", timeout=0.5, retries=0)
    with pytest.raises(GatewayUnavailable) as exc:
        client.ask("سؤال")
    assert "127.0.0.1:9" in str(exc.value)


def test_health_in_mock_mode():
    assert RAGClient(mock=True).health()["llm_mode"] == "mock"
