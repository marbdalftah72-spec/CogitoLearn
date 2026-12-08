"""عقود البيانات المشتركة لطبقة الهولوجرام.

كل جزء من أجزاء الهاردوير (الأفاتار، الشاشة، الصوت، جسر RAG) والـgateway
بيتكلموا بالنماذج دي، فأي تغيير في جزء ميقدرش يكسر جزء تاني بصمت.
"""
from __future__ import annotations

import time
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class SessionState(str, Enum):
    """حالات الجلسة الصوتية الستة المطلوبة في تاسك نور."""
    IDLE = "idle"
    LISTENING = "listening"
    THINKING = "thinking"
    SPEAKING = "speaking"
    ERROR = "error"


class AvatarExpression(str, Enum):
    NEUTRAL = "neutral"
    THINKING = "thinking"
    SPEAKING = "speaking"
    HAPPY = "happy"
    CONFUSED = "confused"


class Source(BaseModel):
    chunk_id: Optional[str] = None
    lecture_id: Optional[str] = None
    score: Optional[float] = None
    text: Optional[str] = None


class Answer(BaseModel):
    """إجابة مربوطة بالمحاضرة + مصادرها، أو امتناع صريح."""

    question: str
    answer: str
    sources: List[Any] = Field(default_factory=list)
    source_details: List[Dict[str, Any]] = Field(default_factory=list)
    abstained: bool = False
    abstain_reason: Optional[str] = None
    route: Optional[str] = None
    verified: Optional[Any] = None
    latency_ms: Optional[float] = None
    provider: str = "cogitolearn-gateway"


class SessionEvent(BaseModel):
    """حدث واحد على ناقل الجلسة: بيوصل للشاشة والأفاتار والصوت في نفس اللحظة."""

    seq: int = 0
    state: SessionState = SessionState.IDLE
    expression: AvatarExpression = AvatarExpression.NEUTRAL
    question: Optional[str] = None
    answer: Optional[str] = None
    sources: List[Any] = Field(default_factory=list)
    detail: Optional[str] = None
    ts: float = Field(default_factory=time.time)

    def public(self) -> Dict[str, Any]:
        data = self.model_dump()
        data["state"] = self.state.value
        data["expression"] = self.expression.value
        return data


class AskRequest(BaseModel):
    question: str
    lecture_id: str = "default"
    student_id: str = "student_1"


class DisplayConfig(BaseModel):
    """اللي صفحة الشاشة محتاجاه عن التابلت والهرم."""

    tablet_width_px: int = 1920
    tablet_height_px: int = 1200
    flip_vertical: bool = True
    background: str = "#000000"
