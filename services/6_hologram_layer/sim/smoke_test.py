"""اختبار دخان للطبقة كلها من غير متصفح: بيشغّل السيرفر في ثريد وبيتأكد
إن كل الـendpoints والملفات الثابتة بترد.

    HOLOGRAM_MOCK=1 python sim/smoke_test.py
"""
from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

os.environ.setdefault("HOLOGRAM_MOCK", "1")
os.environ.setdefault("HOLOGRAM_LOG", "/tmp/hologram-smoke.jsonl")

import requests  # noqa: E402
import uvicorn  # noqa: E402

from hologram.server import app  # noqa: E402

PORT = int(os.getenv("SMOKE_PORT", "8109"))
BASE = f"http://127.0.0.1:{PORT}"


def wait_ready(timeout: float = 20.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if requests.get(BASE + "/api/health", timeout=1).status_code == 200:
                return True
        except requests.RequestException:
            time.sleep(0.3)
    return False


def main() -> int:
    config = uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    if not wait_ready():
        print("فشل: السيرفر مقامش")
        return 1

    failures = 0
    health = requests.get(BASE + "/api/health", timeout=5).json()
    print("health:", health)
    if not health.get("mock"):
        print("تحذير: مش في وضع mock")

    ask = requests.post(BASE + "/api/ask", json={"question": "اشرح الattention"}, timeout=10)
    print("ask:", ask.status_code, str(ask.json())[:160])
    if ask.status_code != 200:
        failures += 1

    state = requests.get(BASE + "/api/state", timeout=5).json()
    print("state:", state.get("state"), "| q:", state.get("question"))
    if state.get("state") != "idle":
        failures += 1

    plan = requests.get(BASE + "/api/pyramid", params={"width": 240, "height": 160}, timeout=5).json()
    print("pyramid base_side:", plan["plan"]["base_side"])

    for path in ["/", "/static/voice.html", "/static/avatar.html", "/static/hologram.html",
                 "/static/integration.html", "/static/vendor/three.module.js",
                 "/static/avatar.js", "/static/voice.js"]:
        code = requests.get(BASE + path, timeout=5).status_code
        print(f"  {path} -> {code}")
        if code != 200:
            failures += 1

    server.should_exit = True
    time.sleep(0.5)
    print("فشل:", failures)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
