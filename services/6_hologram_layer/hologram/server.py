"""سيرفر طبقة الهولوجرام: ناقل واحد بين الصوت والأفاتار والشاشة والباك-إند.

    GET  /                      صفحة البداية (روابط الصوت/الأفاتار/الشاشة)
    GET  /api/health            حالة الـgateway (أو وضع mock)
    POST /api/ask               {"question","lecture_id","student_id"} -> إجابة + مصادر
    GET  /api/state             آخر حدث على الناقل
    GET  /api/pyramid           أبعاد الهرم من مقاس التابلت
    GET  /api/config            إعدادات الشاشة
    WS   /ws                    بث أحداث الجلسة لكل الأجزاء في نفس اللحظة
"""
from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import Any, Dict, List, Set

from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from .contracts import AskRequest, DisplayConfig, SessionEvent
from .orchestrator import HologramSession
from .pyramid import plan as pyramid_plan
from .rag_client import GatewayUnavailable, RAGClient

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

MOCK = os.getenv("HOLOGRAM_MOCK", "0") == "1"
LECTURE_ID = os.getenv("HOLOGRAM_LECTURE_ID", "default")
LOG_PATH = Path(os.getenv("HOLOGRAM_LOG", str(BASE_DIR / "session_log.jsonl")))

client = RAGClient(mock=MOCK)
session = HologramSession(client=client, log_path=LOG_PATH)

_clients: Set[WebSocket] = set()
_loop: asyncio.AbstractEventLoop | None = None


@asynccontextmanager
async def lifespan(_: FastAPI):
    global _loop
    _loop = asyncio.get_running_loop()
    session.subscribe(_broadcast)
    yield
    session.unsubscribe(_broadcast)


app = FastAPI(title="CogitoLearn Hologram Layer", version="1.0.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def _broadcast(event: SessionEvent) -> None:
    """بيتبعت من أي thread: بيحوّل الحدث لبث على الـWebSocket في اللوب الرئيسي."""
    if _loop is None:
        return
    payload = event.public()
    for ws in list(_clients):
        try:
            asyncio.run_coroutine_threadsafe(ws.send_json(payload), _loop)
        except Exception:
            _clients.discard(ws)


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return (STATIC_DIR / "index.html").read_text(encoding="utf-8")


@app.get("/api/health")
def health() -> Dict[str, Any]:
    try:
        gateway = client.health()
        reachable = True
    except GatewayUnavailable as exc:
        gateway = {"error": str(exc)}
        reachable = False
    return {"hologram": "ok", "mock": MOCK, "gateway_reachable": reachable,
            "gateway": gateway, "lecture_id": LECTURE_ID}


@app.post("/api/ask")
def ask(req: AskRequest) -> Dict[str, Any]:
    answer = session.ask(req.question, lecture_id=req.lecture_id or LECTURE_ID)
    return answer.model_dump()


@app.get("/api/state")
def state() -> Dict[str, Any]:
    return session.last_event.public()


@app.get("/api/pyramid")
def pyramid(width: float, height: float, unit: str = "mm",
            px_width: int = 1920, px_height: int = 1200) -> Dict[str, Any]:
    p = pyramid_plan(width, height, unit=unit, px_width=px_width, px_height=px_height)
    return {"plan": p.to_dict(), "cut_plan": p.cut_plan_text()}


@app.get("/api/config")
def config() -> Dict[str, Any]:
    return DisplayConfig().model_dump()


@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket) -> None:
    await websocket.accept()
    _clients.add(websocket)
    try:
        await websocket.send_json(session.last_event.public())
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        _clients.discard(websocket)
    except Exception:
        _clients.discard(websocket)


def main() -> int:
    import uvicorn
    uvicorn.run(app, host=os.getenv("HOLOGRAM_HOST", "0.0.0.0"),
                port=int(os.getenv("HOLOGRAM_PORT", "8100")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


# لما الباك-إند يقع: 503 برسالة واضحة بدل 500
from fastapi.responses import JSONResponse


@app.exception_handler(GatewayUnavailable)
async def _gateway_unavailable_handler(request, exc):
    return JSONResponse(status_code=503, content={"detail": str(exc)})
