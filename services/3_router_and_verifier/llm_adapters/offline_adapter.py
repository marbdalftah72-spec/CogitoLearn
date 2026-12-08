"""Deterministic, network-free stand-in for the LLM calls the RAG path makes.

It is used only when no LLM API key is configured, so the pipeline degrades to
extractive answers instead of failing every request. It is not a language
model: routing is keyword based, answers are sentences lifted from the
retrieved context, and verification is lexical overlap. Set STRICT_PROVIDER=1
to keep the old behaviour (a hard MissingAPIKeyError) instead.
"""

import json
import re
from typing import Any, Dict, List, Optional

from common.lexical import content_tokens, overlap_ratio, tokenize

_SENTENCE_RE = re.compile(r"(?<=[.!?؟])\s+|\n+")

NOT_AVAILABLE = "The information is not available in the lecture."
CHUNK_MARKER_RE = re.compile(r"\[Chunk [^\]]*\]")

def _tokens(text: str) -> List[str]:
    return tokenize(text)


def _content_tokens(text: str) -> List[str]:
    return content_tokens(text)


def _sentences(text: str) -> List[str]:
    parts = [s.strip(" -•*\t") for s in _SENTENCE_RE.split(text or "")]
    return [p for p in parts if len(p.split()) >= 4]


def _between(text: str, start: str, end: Optional[str] = None) -> str:
    index = text.find(start)
    if index < 0:
        return ""
    index += len(start)
    if end:
        stop = text.find(end, index)
        if stop >= 0:
            return text[index:stop].strip()
    return text[index:].strip()


def _overlap_ratio(source: str, reference: str) -> float:
    return overlap_ratio(source, reference)


def _rank_sentences(question: str, context: str, limit: int) -> List[str]:
    """Sentences of the context most related to the question, in original order."""
    wanted = set(_content_tokens(question))
    candidates = _sentences(CHUNK_MARKER_RE.sub(" ", context))
    if not candidates:
        return []
    scored = []
    for position, sentence in enumerate(candidates):
        tokens = set(_content_tokens(sentence))
        score = len(wanted & tokens)
        scored.append((score, position, sentence))
    ranked = sorted(scored, key=lambda item: (-item[0], item[1]))
    chosen = ranked[:limit]
    if wanted and chosen and chosen[0][0] == 0:
        return []
    return [sentence for _, _, sentence in sorted(chosen, key=lambda item: item[1])]


class OfflineLLMAdapter:
    """Implements the same call_llm/parse_json surface as UnifiedLLMAdapter."""

    name = "offline-deterministic"

    def call_llm(
        self,
        prompt: str,
        system: str = "You are an AI Academic Tutor.",
        temperature: float = 0.0,
        max_tokens: int = 800,
        retries: int = 1,
    ) -> str:
        lowered = (prompt or "").lower()
        if '"route"' in prompt and "router" in lowered:
            return self._route(prompt)
        if "strict fact-checker" in lowered:
            return self._verify(prompt)
        if "Bullet points:" in prompt:
            return self._bullets(prompt)
        if "Final summary:" in prompt:
            return _between(prompt, "Partial summaries:", "Final summary:")
        if "Student Question:" in prompt:
            return self._answer(prompt)
        if "Summary:" in prompt:
            return self._summary(prompt)
        return ""

    @staticmethod
    def parse_json(text: str) -> Optional[Dict[str, Any]]:
        match = re.search(r"\{.*\}", text or "", re.S)
        if not match:
            return None
        try:
            return json.loads(match.group(0))
        except Exception:
            return None

    def _route(self, prompt: str) -> str:
        question = _between(prompt, "Message:")
        lowered = question.lower()
        words = set(_tokens(lowered))
        greetings = {"hi", "hello", "hey", "ازيك", "صباح", "مساء"}
        if words & greetings or "صباح الخير" in lowered or "مساء الخير" in lowered:
            route, topic = "out_of_scope", ""
        elif any(w in lowered for w in ("summarize the whole", "whole lecture", "entire lecture", "لخص المحاضرة", "لخص كل")):
            route, topic = "summarize_all", ""
        elif any(w in lowered for w in ("summar", "لخص", "تلخيص")):
            route, topic = "summarize_topic", question
        else:
            route, topic = "qa", ""
        return json.dumps({"route": route, "topic": topic}, ensure_ascii=False)

    def _verify(self, prompt: str) -> str:
        context = _between(prompt, "Context:", "Question:")
        answer = _between(prompt, "Answer:", "Return ONLY JSON:")
        ratio = _overlap_ratio(answer, context)
        grounded = ratio >= 0.70
        return json.dumps(
            {
                "grounded": grounded,
                "score": round(ratio * 10, 2),
                "unsupported_claims": [] if grounded else ["answer not supported by context"],
            }
        )

    def _answer(self, prompt: str) -> str:
        context = _between(prompt, "Context:", "Student Question:")
        question = _between(prompt, "Student Question:", "Answer:")
        picked = _rank_sentences(question, context, limit=3)
        if not picked:
            return NOT_AVAILABLE
        return " ".join(picked)

    def _summary(self, prompt: str) -> str:
        question = _between(prompt, "Student request:", "Content:")
        context = _between(prompt, "Content:", "Summary:")
        picked = _rank_sentences(question, context, limit=4)
        if not picked:
            picked = _sentences(CHUNK_MARKER_RE.sub(" ", context))[:4]
        return " ".join(picked)

    def _bullets(self, prompt: str) -> str:
        excerpt = _between(prompt, "Excerpt:", "Bullet points:")
        picked = _sentences(CHUNK_MARKER_RE.sub(" ", excerpt))[:4]
        return "\n".join(f"- {sentence}" for sentence in picked)
