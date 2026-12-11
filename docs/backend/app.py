"""CogitoLearn lite backend: stdlib only, no heavy models.

Run:  python3 backend/app.py   (PORT env, default 8000)
Endpoints: /api/health /api/team /api/additions /api/ask?q= /api/quiz
Heavy ingestion/embedding stays local per hosting_plan.md.
"""
import json, os
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs

TEAM = [
    {"name": "يمنى أيمن", "role": "الابتلاع متعدد الوسائط"},
    {"name": "محمد علاء", "role": "قواعد المتجهات ورسم المعرفة الشخصي PKG"},
    {"name": "محمد السيد", "role": "RAG ونموذج اللغة LLM"},
    {"name": "عمار عبد الفتاح", "role": "التربية التعليمية التكيفية"},
    {"name": "نور الدين", "role": "النظام والربط"},
    {"name": "قائد الفريق", "role": "غير مسمّى في التقسيم الرسمي"},
]
TIMELINE = {"start": "2026-11-12", "goal_before_discussion": "2026-12-01"}
HOLOGRAM_TEAM = [
    {"name": "محمد", "role": "الأفاتار ثلاثي الأبعاد VRM"},
    {"name": "محمد علاء", "role": "عرض الهولوغرام"},
    {"name": "نور", "role": "المحادثة الصوتية"},
    {"name": "عمار", "role": "ربط RAG"},
    {"name": "يمنى", "role": "التكامل النهائي والاختبار"},
]
HOLOGRAM_NOTE = "الشخصية الجاهزة مفضّلة"
ADDITIONS = ["forgetting_bkt", "mcq_gate", "avatar_directive", "confidence_calibration",
             "mastery_rerank", "teacher_heatmap", "misconception_clustering",
             "embedding_guard", "due_review_planner", "prereq_path", "item_analysis",
             "irt_cat_selector", "citation_checker", "session_report", "synthetic_learner"]
KB = {"bkt": "BKT يقدّر إتقان كل مفهوم ويحدّثه مع كل إجابة.",
      "هولوغرام": "انعكاس Pepper's Ghost على هرم أكريليك بأربع صور مدوّرة.",
      "مراجعة": "FSRS يجدول المراجعة بحسب قابلية الاسترجاع."}

class H(BaseHTTPRequestHandler):
    def _json(self, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        u = urlparse(self.path); q = parse_qs(u.query)
        if u.path == "/api/health": self._json({"ok": True, "mode": "lite", "heavy_models": "local"})
        elif u.path == "/api/team": self._json({"team": TEAM, "timeline": TIMELINE})
        elif u.path == "/api/hologram-team": self._json({"team": HOLOGRAM_TEAM, "note": HOLOGRAM_NOTE})
        elif u.path == "/api/additions": self._json({"count": len(ADDITIONS), "additions": ADDITIONS})
        elif u.path == "/api/quiz": self._json({"question": "في BKT، ماذا يحدث للإتقان بعد إجابة صحيحة؟",
                                                 "options": ["يرتفع", "ينخفض دائمًا", "لا يتغير"], "answer": 0})
        elif u.path == "/api/ask":
            text = (q.get("q") or [""])[0].lower()
            hit = next((v for k, v in KB.items() if k in text), None)
            self._json({"answer": hit or "لا دليل في قاعدة العرض الصغيرة.", "grounded": bool(hit)})
        else: self._json({"service": "CogitoLearn lite backend", "endpoints": ["/api/health", "/api/team", "/api/additions", "/api/quiz", "/api/ask?q=bkt"]})
    def log_message(self, *a): pass

if __name__ == "__main__":
    HTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8000"))), H).serve_forever()
