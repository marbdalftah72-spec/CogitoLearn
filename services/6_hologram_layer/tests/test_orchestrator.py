import json

import pytest

from hologram.orchestrator import HologramSession
from hologram.rag_client import RAGClient


def _session(tmp_path=None):
    client = RAGClient(mock=True)
    return HologramSession(client=client, log_path=(tmp_path / "log.jsonl") if tmp_path else None)


def test_full_turn_emits_the_expected_state_sequence(tmp_path):
    session = _session(tmp_path)
    events = []
    session.subscribe(events.append)
    answer = session.ask("اشرح الattention")
    assert answer.abstained is False
    assert [e.state.value for e in events] == ["listening", "thinking", "speaking", "idle"]
    assert events[2].expression.value == "speaking"
    assert events[-1].sources == [1, 3]


def test_abstention_turns_the_avatar_confused():
    session = _session()
    events = []
    session.subscribe(events.append)
    answer = session.ask("مين فاز في ماتش امبارح؟")
    assert answer.abstained is True
    assert events[2].expression.value == "confused"
    assert events[2].detail == "abstained"


def test_empty_question_is_rejected():
    session = _session()
    with pytest.raises(ValueError):
        session.ask("   ")


def test_events_are_appended_to_the_session_log(tmp_path):
    session = _session(tmp_path)
    session.ask("اشرح الattention")
    lines = (tmp_path / "log.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 4
    first = json.loads(lines[0])
    assert first["state"] == "listening"
    assert first["question"] == "اشرح الattention"


def test_history_keeps_the_turn_for_the_report():
    session = _session()
    session.ask("اشرح الattention")
    assert len(session.history) == 1
    assert session.history[0]["abstained"] is False
