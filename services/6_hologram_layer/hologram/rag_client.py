"""جسر الهولوجرام مع باك-إند CogitoLearn (تاسك عمار: CogitoLearn RAG Integration).

بيتكلم مع الـgateway بتاع الخدمة 5 اللي بيعرض الـRAG (الخدمة 3) والذاكرة (الخدمة 2):

    POST /rag/chat        {"question": ..., "lecture_id": ...}
    GET  /rag/summarize   ?lecture_id=...
    GET  /health

وفيه وضع mock بيشتغل من غير سيرفر خالص، عشان الديمو يشتغل لو الباك-إند وقع
أو لو بنجرب الأفاتار والشاشة لوحدهم.
"""
from __future__ import annotations

import os
import time
from typing import Any, Dict, List, Optional

import requests

from .contracts import Answer

DEFAULT_BASE_URL = os.getenv("COGITO_GATEWAY_URL", "http://127.0.0.1:8000")

# إجابات وهمية للوضع اللي من غير سيرفر — بتغطي حالة الإجابة وحالة الامتناع.
MOCK_ANSWERS: Dict[str, Dict[str, Any]] = {
    "attention": {
        "answer": "Attention بيستبدل عنق الزجاجة في الـRNN باتصالات مباشرة بين كل التوكنز، "
                  "فالتدريب بيتوازى بالكامل على الـhardware، ومسار الاعتماد بين أي توكنين ثابت الطول.",
        "sources": [1, 3],
        "source_details": [{"chunk_id": 1, "lecture_id": "sample_lecture", "score": 0.82}],
        "verified": True,
        "route": "qa",
        "abstained": False,
    },
    "bloom": {
        "answer": "مستويات بلوم الستة: التذكر، الفهم، التطبيق، التحليل، التقييم، الإبداع. "
                  "البنك بيولّد سؤال على كل مستوى من نفس المفهوم.",
        "sources": [2],
        "source_details": [{"chunk_id": 2, "lecture_id": "sample_lecture", "score": 0.77}],
        "verified": True,
        "route": "qa",
        "abstained": False,
    },
}


ALIASES = {
    "attention": ["attention", "الانتباه", "الـattention"],
    "bloom": ["bloom", "بلوم"],
}


class GatewayUnavailable(RuntimeError):
    """الباك-إند مش راد أو مش موجود."""


class RAGClient:
    def __init__(self, base_url: Optional[str] = None, timeout: float = 30.0,
                 mock: bool = False, retries: int = 1) -> None:
        self.base_url = (base_url or DEFAULT_BASE_URL).rstrip("/")
        self.timeout = timeout
        self.mock = mock
        self.retries = max(0, retries)

    # ---------- helpers ----------
    def _url(self, path: str) -> str:
        return f"{self.base_url}{path}"

    def _request(self, method: str, path: str, **kwargs) -> Dict[str, Any]:
        last_error: Optional[Exception] = None
        for attempt in range(self.retries + 1):
            try:
                response = requests.request(
                    method, self._url(path), timeout=self.timeout, **kwargs
                )
                if response.status_code >= 400:
                    raise GatewayUnavailable(
                        f"{method} {path} رجع {response.status_code}: {response.text[:300]}"
                    )
                return response.json()
            except requests.RequestException as exc:  # شبكة/مهلة
                last_error = exc
                if attempt < self.retries:
                    time.sleep(0.5 * (attempt + 1))
        raise GatewayUnavailable(
            f"مش قادر أوصل للـgateway على {self.base_url} ({last_error}). "
            "شغّل الخدمة 5 أو استخدم HOLOGRAM_MOCK=1."
        ) from last_error

    # ---------- API ----------
    def health(self) -> Dict[str, Any]:
        if self.mock:
            return {"status": "ok", "llm_mode": "mock", "service": "hologram-mock"}
        return self._request("GET", "/health")

    def ask(self, question: str, lecture_id: str = "default") -> Answer:
        started = time.time()
        if self.mock:
            payload = self._mock_payload(question)
        else:
            payload = self._request(
                "POST", "/rag/chat",
                json={"question": question, "lecture_id": lecture_id},
            )
        return Answer(
            question=question,
            answer=payload.get("answer", ""),
            sources=payload.get("sources", []) or [],
            source_details=payload.get("source_details", []) or [],
            abstained=bool(payload.get("abstained", False)),
            abstain_reason=payload.get("abstain_reason"),
            route=payload.get("route"),
            verified=payload.get("verified"),
            latency_ms=round((time.time() - started) * 1000, 1),
            provider="mock" if self.mock else self.base_url,
        )

    def summarize(self, lecture_id: str = "default") -> Answer:
        if self.mock:
            return Answer(
                question=f"ملخص {lecture_id}",
                answer="ملخص تجريبي: المحاضرة بتشرح الـattention وأسباب تفوقه على الـRNN.",
                sources=["all"], provider="mock",
            )
        payload = self._request("GET", "/rag/summarize", params={"lecture_id": lecture_id})
        return Answer(
            question=f"ملخص {lecture_id}",
            answer=payload.get("answer", ""),
            sources=payload.get("sources", []) or [],
            route=payload.get("route"),
            verified=payload.get("verified"),
            provider=self.base_url,
        )

    # ---------- mock ----------
    def _mock_payload(self, question: str) -> Dict[str, Any]:
        low = question.lower()
        for key, payload in MOCK_ANSWERS.items():
            if any(alias.lower() in low for alias in ALIASES.get(key, [key])):
                return dict(payload)
        return {
            "answer": "المعلومة دي مش موجودة في المحاضرة.",
            "sources": [],
            "source_details": [],
            "abstained": True,
            "abstain_reason": "no_evidence",
            "route": "qa",
            "verified": None,
        }
