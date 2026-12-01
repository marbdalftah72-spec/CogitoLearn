import os
import sys
import importlib
from typing import Dict, Any

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
if ROOT_DIR not in sys.path:
    sys.path.append(ROOT_DIR)

ingestion_mod = importlib.import_module("services.1_ingestion_pipeline.pipeline")
memory_mod = importlib.import_module("services.2_memory_and_pkg.memory_service")
rag_mod = importlib.import_module("services.3_router_and_verifier.rag_engine")
pedagogy_mod = importlib.import_module("services.4_adaptive_pedagogy.pedagogy_coordinator")

gemini_key = os.getenv("GEMINI_API_KEY", "")

ingestion_pipeline = ingestion_mod.IngestionPipeline(gemini_api_key=gemini_key)
memory_service = memory_mod.MemoryService(
    qdrant_url=os.getenv("QDRANT_URL"),
    qdrant_api_key=os.getenv("QDRANT_API_KEY"),
)
rag_engine = rag_mod.RAGEngine(memory_service=memory_service)
pedagogy_coordinator = pedagogy_mod.PedagogyCoordinator(
    gemini_api_key=gemini_key,
    state_persistence_path="data/student_states.json",
)

# In-memory store mapping lecture_id -> {"spans": [...], "concepts": [...], "edges": [...]}
lecture_store: Dict[str, Dict[str, Any]] = {}