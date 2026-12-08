from hologram.contracts import (Answer, AskRequest, AvatarExpression,
                                SessionEvent, SessionState)


def test_session_event_public_serialises_enums():
    event = SessionEvent(state=SessionState.THINKING, expression=AvatarExpression.THINKING,
                         question="اشرح attention")
    data = event.public()
    assert data["state"] == "thinking"
    assert data["expression"] == "thinking"
    assert data["question"] == "اشرح attention"
    assert isinstance(data["ts"], float)


def test_answer_defaults_are_safe():
    a = Answer(question="q", answer="a")
    assert a.abstained is False
    assert a.sources == []
    assert a.source_details == []


def test_ask_request_defaults():
    req = AskRequest(question="سؤال")
    assert req.lecture_id == "default"
    assert req.student_id == "student_1"
