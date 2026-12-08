"""منسّق الجلسة: بيربط الصوت بالـRAG بالأفاتار بالشاشة (تاسك يمنى: Final Integration).

كل سؤال بيمشي على المسار ده:

    LISTENING -> THINKING (نداء الـRAG) -> SPEAKING (نفس الإجابة للأفاتار والشاشة) -> IDLE

والأحداث بتتسجل في session_log.jsonl وبتتبعت لكل المستمعين (WebSocket hub)،
فالشاشة والأفاتار بيغيروا حالتهم في نفس اللحظة من غير ما يعرفوا حاجة عن بعض.
"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from .contracts import Answer, AvatarExpression, SessionEvent, SessionState
from .rag_client import GatewayUnavailable, RAGClient

Listener = Callable[[SessionEvent], None]


class HologramSession:
    def __init__(self, client: Optional[RAGClient] = None,
                 log_path: Optional[Path] = None) -> None:
        self.client = client or RAGClient()
        self.log_path = Path(log_path) if log_path else None
        self._listeners: List[Listener] = []
        self._lock = threading.Lock()
        self._seq = 0
        self.last_event = SessionEvent(state=SessionState.IDLE)
        self.history: List[Dict[str, Any]] = []

    # ---------- observers ----------
    def subscribe(self, listener: Listener) -> None:
        with self._lock:
            self._listeners.append(listener)

    def unsubscribe(self, listener: Listener) -> None:
        with self._lock:
            if listener in self._listeners:
                self._listeners.remove(listener)

    def _emit(self, state: SessionState, expression: AvatarExpression,
              question: Optional[str] = None, answer: Optional[str] = None,
              sources: Optional[List[Any]] = None,
              detail: Optional[str] = None) -> SessionEvent:
        with self._lock:
            self._seq += 1
            event = SessionEvent(
                seq=self._seq, state=state, expression=expression,
                question=question, answer=answer, sources=sources or [],
                detail=detail,
            )
            self.last_event = event
            listeners = list(self._listeners)
        for listener in listeners:
            try:
                listener(event)
            except Exception:  # مستمع واقع ميكسرش الجلسة
                pass
        if self.log_path is not None:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with self.log_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(event.public(), ensure_ascii=False) + "\n")
        return event

    # ---------- session ----------
    def listen(self, question: str = "") -> SessionEvent:
        """بداية الكلام: الأفاتار بيبص للمستخدم والشاشة بتوضح إنها بتسمع."""
        return self._emit(SessionState.LISTENING, AvatarExpression.NEUTRAL,
                          question=question or None)

    def ask(self, question: str, lecture_id: str = "default") -> Answer:
        question = (question or "").strip()
        if not question:
            self._emit(SessionState.ERROR, AvatarExpression.CONFUSED,
                       detail="سؤال فاضي")
            raise ValueError("السؤال فاضي")

        self._emit(SessionState.LISTENING, AvatarExpression.NEUTRAL, question=question)
        self._emit(SessionState.THINKING, AvatarExpression.THINKING, question=question)

        try:
            answer = self.client.ask(question, lecture_id=lecture_id)
        except GatewayUnavailable as exc:
            self._emit(SessionState.ERROR, AvatarExpression.CONFUSED,
                       question=question, detail=str(exc))
            raise

        expression = (AvatarExpression.CONFUSED if answer.abstained
                      else AvatarExpression.SPEAKING)
        self._emit(SessionState.SPEAKING, expression, question=question,
                   answer=answer.answer, sources=answer.sources,
                   detail="abstained" if answer.abstained else None)
        self._emit(SessionState.IDLE, AvatarExpression.NEUTRAL, question=question,
                   answer=answer.answer, sources=answer.sources)

        self.history.append({
            "question": question,
            "answer": answer.answer,
            "abstained": answer.abstained,
            "sources": answer.sources,
            "latency_ms": answer.latency_ms,
            "ts": time.time(),
        })
        return answer
