from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from api_routes.services_registry import rag_engine

router = APIRouter(prefix="/rag", tags=["RAG"])
response_cache = {}


class ChatRequest(BaseModel):
    question: str
    lecture_id: Optional[str] = "default"


@router.post("/chat")
def ask_lecture(req: ChatRequest):
    cache_key = f"{req.lecture_id}:{req.question.strip().lower()}"
    if cache_key in response_cache:
        cached = response_cache[cache_key].copy()
        cached["cached"] = True
        return cached

    try:
        result = rag_engine.ask(question=req.question)
        result["cached"] = False
        if result.get("verified") is not False:
            response_cache[cache_key] = result
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/summarize")
def summarize_full_lecture(lecture_id: str = "default"):
    req = ChatRequest(
        question="Summarize the full lecture into clear, well-organized key points.",
        lecture_id=lecture_id,
    )
    return ask_lecture(req)