"""محاكي جلسة كاملة من غير أي عتاد.

بيشتغل من غير ميكروفون ومن غير تابلت ومن غير هرم: بيبعت أسئلة على نفس
المسار اللي الصوت بيمشي عليه (orchestrator -> RAG -> أحداث الحالة) وبيطبع
جدول بالنتيجة والزمن والمصادر، وبيكتب session_log.jsonl.

    python sim/simulate_session.py --mock
    python sim/simulate_session.py --url http://127.0.0.1:8000 --lecture-id sample_lecture
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from hologram.orchestrator import HologramSession  # noqa: E402
from hologram.rag_client import GatewayUnavailable, RAGClient  # noqa: E402

DEFAULT_QUESTIONS = [
    "اشرح الattention في المحاضرة",
    "إيه مستويات بلوم الستة؟",
    "الطقس بكرة هيكون عامل إيه؟",
]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="محاكي جلسة الهولوجرام")
    parser.add_argument("--mock", action="store_true", help="من غير باك-إند (إجابات تجريبية)")
    parser.add_argument("--url", default=None, help="عنوان gateway الخدمة 5")
    parser.add_argument("--lecture-id", default="default")
    parser.add_argument("--question", action="append", help="سؤال إضافي (يتكرر)")
    parser.add_argument("--log", default=str(ROOT / "session_log.jsonl"))
    args = parser.parse_args(argv)

    questions = list(args.question or []) or DEFAULT_QUESTIONS
    client = RAGClient(base_url=args.url, mock=args.mock or not args.url)
    session = HologramSession(client=client, log_path=Path(args.log))

    states = []
    session.subscribe(lambda e: states.append(e.state.value))

    print(f"الوضع: {'mock' if client.mock else client.base_url} | المحاضرة: {args.lecture_id}")
    print("-" * 78)
    failures = 0
    for q in questions:
        states.clear()
        try:
            answer = session.ask(q, lecture_id=args.lecture_id)
        except (GatewayUnavailable, ValueError) as exc:
            failures += 1
            print(f"فشل | {q}\n     {exc}")
            continue
        tag = "امتناع" if answer.abstained else "إجابة"
        print(f"{tag} | {q}")
        print(f"     الحالات: {' -> '.join(states)}")
        print(f"     الزمن: {answer.latency_ms} ms | المصادر: {answer.sources or '-'}")
        print(f"     {answer.answer[:160]}")
    print("-" * 78)
    print(f"تمّت {len(questions)} أسئلة، فشل {failures}. السجل: {args.log}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
