import os
import sys
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.abspath(os.path.join(BASE_DIR, "../.."))
for path in (BASE_DIR, ROOT_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from api_routes.ingestion_router import router as ingestion_router
from api_routes.rag_router import router as rag_router
from api_routes.pedagogy_router import router as pedagogy_router

app = FastAPI(
    title="CogitoLearn API Gateway",
    description="Unified FastAPI backend integrating Ingestion, Memory/PKG, RAG, and Adaptive Pedagogy.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ingestion_router)
app.include_router(rag_router)
app.include_router(pedagogy_router)


@app.get("/services", tags=["System"])
def services_status():
    """Every service the gateway is wired to, and what each one can currently do."""
    from api_routes.services_registry import services_status as _status

    return _status()


@app.get("/health", tags=["System"])
def health_check():
    from api_routes.services_registry import rag_engine

    provider = getattr(rag_engine.llm, "provider", None)
    return {
        "status": "ok",
        "service": "cogitolearn-gateway",
        "llm_mode": provider() if callable(provider) else "unknown",
    }