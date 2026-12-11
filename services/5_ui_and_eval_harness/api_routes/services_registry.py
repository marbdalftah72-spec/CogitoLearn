from collections import defaultdict
import importlib
import json
import logging
import os
import re
import sys
import tempfile
import time
import types
import uuid
from pathlib import Path
from typing import Any, BinaryIO, Dict, List, Optional, Union

import numpy as np
import requests
import torch

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

try:
    import google.generativeai as genai
except ImportError:
    genai = None

logger = logging.getLogger(__name__)


def _register_safe_globals() -> None:
    """Allowlist trusted globals required by Pyannote / Lightning / OmegaConf checkpoints."""
    add_safe = getattr(torch.serialization, "add_safe_globals", None)
    if not callable(add_safe):
        return

    candidates = [
        list,
        dict,
        int,
        defaultdict,
        Any,
    ]

    optional_imports = [
        ("torch.torch_version", "TorchVersion"),
        ("omegaconf.listconfig", "ListConfig"),
        ("omegaconf.dictconfig", "DictConfig"),
        ("omegaconf.base", "ContainerMetadata"),
        ("omegaconf.base", "Metadata"),
        ("omegaconf.nodes", "AnyNode"),
        ("pyannote.audio.core.model", "Introspection"),
        ("pyannote.audio.core.task", "Specifications"),
        ("pyannote.audio.core.task", "Problem"),
        ("pyannote.audio.core.task", "Resolution"),
    ]

    for module_name, attr_name in optional_imports:
        try:
            mod = __import__(module_name, fromlist=[attr_name])
            obj = getattr(mod, attr_name, None)
            if obj is not None:
                candidates.append(obj)
        except Exception as exc:
            logger.debug("Optional safe global %s.%s skipped: %s", module_name, attr_name, exc)

    try:
        add_safe(candidates)
    except Exception as exc:
        logger.warning("Failed to register PyTorch safe globals: %s", exc)


_register_safe_globals()

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
if ROOT_DIR not in sys.path:
    sys.path.append(ROOT_DIR)

if load_dotenv is not None:
    for env_candidate in (
        os.path.join(ROOT_DIR, ".env"),
        os.path.join(ROOT_DIR, "configs", ".env"),
    ):
        if os.path.exists(env_candidate):
            load_dotenv(env_candidate, override=False)

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"


def get_gemini_model_name() -> str:
    """Return the centralized Gemini model name from environment or default."""
    configured = (os.getenv("GEMINI_MODEL") or "").strip()
    return configured or DEFAULT_GEMINI_MODEL


def _install_gemini_hf_interceptor() -> None:
    # Preserve the real HuggingFace SentenceTransformer.
    try:
        importlib.import_module("sentence_transformers")
    except ImportError as exc:
        raise RuntimeError(
            "sentence-transformers is required for BGE-M3 embeddings."
        ) from exc


# _install_gemini_hf_interceptor()

from common.contracts import BoundingBox, EvidenceSpan, MediaModality, UnifiedDocumentAST


class MissingAPIKeyError(RuntimeError):
    """Raised when no LLM API key is configured."""


class UnifiedLLMAdapter:
    # LLM wrapper used by the RAG engine. Works with Gemini or any
    # OpenAI-compatible endpoint (Groq, OpenAI, ...).

    def __init__(self) -> None:
        self.base_url = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
        self.groq_model = os.getenv("LLM_MODEL", "openai/gpt-oss-120b")
        self.gemini_model = get_gemini_model_name()

    @staticmethod
    def _is_rate_limit_error(exc: Exception) -> bool:
        status_code = getattr(exc, "status_code", None)
        if status_code in (413, 429):
            return True
        msg = str(exc).lower()
        return (
            "429" in msg
            or "resource_exhausted" in msg
            or "rate limit" in msg
            or "quota exceeded" in msg
        )

    def _resolve_provider(self) -> tuple[str, str]:
        preferred = os.getenv("LLM_PROVIDER", "").strip().lower()
        gemini_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or ""
        groq_key = (
            os.getenv("GROQ_API_KEY")
            or os.getenv("LLM_API_KEY")
            or os.getenv("OPENAI_API_KEY")
            or ""
        )

        if preferred == "gemini" and gemini_key:
            return "gemini", gemini_key
        if preferred in ("groq", "openai") and groq_key:
            return "openai_compat", groq_key

        if gemini_key:
            return "gemini", gemini_key
        if groq_key:
            return "openai_compat", groq_key

        raise MissingAPIKeyError(
            "No LLM API key configured. Set GEMINI_API_KEY (or GOOGLE_API_KEY) or GROQ_API_KEY "
            "in a .env file at the project root or in your environment variables."
        )

    def _call_gemini(
        self, api_key: str, prompt: str, system: str, temperature: float, max_tokens: int
    ) -> str:
        if genai is None:
            raise RuntimeError("google-generativeai package is not installed.")
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel(
            model_name=self.gemini_model,
            system_instruction=system if system else None,
        )
        response = model.generate_content(
            prompt,
            generation_config={
                "temperature": temperature,
                "max_output_tokens": max_tokens,
            },
        )
        return (getattr(response, "text", None) or "").strip()

    def _call_openai_compat(
        self, api_key: str, prompt: str, system: str, temperature: float, max_tokens: int
    ) -> str:
        resp = requests.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.groq_model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                "temperature": temperature,
                "max_tokens": max_tokens,
            },
            timeout=90,
        )
        if resp.status_code in (413, 429):
            err = RuntimeError(f"Rate limited ({resp.status_code}): {resp.text}")
            err.status_code = resp.status_code  # type: ignore[attr-defined]
            raise err
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"].strip()

    def call_llm(
        self,
        prompt: str,
        system: str = "You are an AI Academic Tutor.",
        temperature: float = 0.0,
        max_tokens: int = 800,
        retries: int = 4,
    ) -> str:
        provider, api_key = self._resolve_provider()
        for attempt in range(retries):
            try:
                if provider == "gemini":
                    return self._call_gemini(api_key, prompt, system, temperature, max_tokens)
                return self._call_openai_compat(api_key, prompt, system, temperature, max_tokens)
            except MissingAPIKeyError:
                raise
            except Exception as exc:
                if self._is_rate_limit_error(exc) and attempt < retries - 1:
                    wait = 10 * (attempt + 1)
                    logger.warning("LLM rate limited (429/quota). Waiting %ss...", wait)
                    time.sleep(wait)
                elif attempt == retries - 1:
                    raise
                else:
                    time.sleep(2)
        return ""

    @staticmethod
    def parse_json(text: str) -> Optional[Dict[str, Any]]:
        match = re.search(r"\{.*\}", text, re.S)
        if not match:
            return None
        try:
            return json.loads(match.group(0))
        except Exception:
            return None


class Service1IngestionAdapter:
    # Connects uploaded files to Service 1's loaders. PDFs go through
    # pypdfium2 first and fall back to Gemini when no text is found.

    def __init__(self, fallback_pipeline: Any) -> None:
        self.fallback_pipeline = fallback_pipeline
        self._service1_root = os.path.join(ROOT_DIR, "services", "1_ingestion_pipeline")
        self._doc_loader: Any = None
        self._audio_loader: Any = None
        self._video_loader: Any = None

    def _ensure_service1_path(self) -> None:
        if self._service1_root not in sys.path:
            sys.path.insert(0, self._service1_root)

    def _get_doc_loader(self) -> Any:
        if self._doc_loader is None:
            self._ensure_service1_path()
            loader_mod = importlib.import_module("src.ingestion.document_loader")
            image_dir = os.path.join(ROOT_DIR, "data", "processed", "extracted_images")
            self._doc_loader = loader_mod.DocumentLoader(image_output_dir=image_dir)
        return self._doc_loader

    def _get_audio_loader(self) -> Any:
        if self._audio_loader is None:
            self._ensure_service1_path()
            audio_mod = importlib.import_module("src.ingestion.audio_loader")
            self._audio_loader = audio_mod.AudioLoader()
        return self._audio_loader

    def _get_video_loader(self) -> Any:
        if self._video_loader is None:
            self._ensure_service1_path()
            video_mod = importlib.import_module("src.ingestion.video_loader")
            self._video_loader = video_mod.VideoLoader(audio_loader=self._get_audio_loader())
        return self._video_loader

    @staticmethod
    def _map_modality(ext: str) -> MediaModality:
        if ext == ".pdf":
            return MediaModality.PDF
        if ext == ".docx":
            return MediaModality.DOCX
        if ext in (".mp3", ".wav", ".m4a", ".ogg", ".flac"):
            return MediaModality.AUDIO
        if ext in (".mp4", ".mkv", ".mov", ".avi", ".webm"):
            return MediaModality.VIDEO
        return MediaModality.SLIDES

    @staticmethod
    def _extract_pdf_pypdfium_fallback(temp_path: str, lecture_id: str) -> List[EvidenceSpan]:
        try:
            pdfium = importlib.import_module("pypdfium2")
        except ImportError:
            return []

        spans: List[EvidenceSpan] = []
        pdf = pdfium.PdfDocument(temp_path)
        try:
            for page_idx in range(len(pdf)):
                page = pdf[page_idx]
                textpage = page.get_textpage()
                text = (textpage.get_text_range() or "").strip()
                textpage.close()
                page.close()
                if text:
                    spans.append(
                        EvidenceSpan(
                            span_id=str(uuid.uuid4()),
                            lecture_id=lecture_id,
                            hierarchy_level=0,
                            modality_kind="PROSE",
                            content_text=text,
                            page_no=page_idx + 1,
                        )
                    )
        finally:
            pdf.close()
        return spans

    @staticmethod
    def _extract_pdf_gemini_ocr(raw_bytes: bytes, lecture_id: str) -> List[EvidenceSpan]:
        api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or ""
        if not api_key or genai is None:
            return []
        try:
            genai.configure(api_key=api_key)
            model = genai.GenerativeModel(get_gemini_model_name())
            prompt = (
                "Extract all readable text, headings, bullet points, and formulas from this lecture PDF. "
                "Separate each slide/page with '---SLIDE---'. Output only the extracted text."
            )
            res = model.generate_content(
                [prompt, {"mime_type": "application/pdf", "data": raw_bytes}]
            )
            extracted = (getattr(res, "text", None) or "").strip()
            if not extracted:
                return []
            slides = [s.strip() for s in extracted.split("---SLIDE---") if s.strip()]
            return [
                EvidenceSpan(
                    span_id=str(uuid.uuid4()),
                    lecture_id=lecture_id,
                    hierarchy_level=0,
                    modality_kind="PROSE",
                    content_text=slide_text,
                    page_no=idx + 1,
                )
                for idx, slide_text in enumerate(slides)
            ]
        except Exception as exc:
            logger.warning("Gemini PDF OCR fallback failed: %s", exc)
            return []

    @staticmethod
    def _convert_elements_to_spans(elements: List[Any], lecture_id: str) -> List[EvidenceSpan]:
        spans: List[EvidenceSpan] = []
        for elem in elements:
            content = (getattr(elem, "content", "") or "").strip()
            if not content:
                continue
            ctype = getattr(elem, "content_type", "PROSE")
            modality_kind = ctype.value if hasattr(ctype, "value") else str(ctype)
            elem_bbox = getattr(elem, "bbox", None)
            bbox = None
            if elem_bbox is not None:
                bbox = BoundingBox(
                    x0=float(elem_bbox.x0),
                    y0=float(elem_bbox.y0),
                    x1=float(elem_bbox.x1),
                    y1=float(elem_bbox.y1),
                )
            spans.append(
                EvidenceSpan(
                    span_id=str(getattr(elem, "element_id", None) or uuid.uuid4()),
                    lecture_id=lecture_id,
                    hierarchy_level=0,
                    modality_kind=modality_kind,
                    content_text=content,
                    page_no=getattr(elem, "page_no", None),
                    bbox=bbox,
                    start_ms=getattr(elem, "start_ms", None),
                    end_ms=getattr(elem, "end_ms", None),
                )
            )
        return spans

    async def ingest_media(
        self, file_stream: BinaryIO, filename: str, course_id: str
    ) -> UnifiedDocumentAST:
        lecture_id = str(uuid.uuid4())
        suffix = Path(filename or "lecture.txt").suffix.lower()

        supported_suffixes = {
            ".txt", ".pdf", ".docx", ".pptx",
            ".mp3", ".wav", ".m4a", ".ogg", ".flac",
            ".mp4", ".mkv", ".mov", ".avi", ".webm",
        }

        if suffix not in supported_suffixes:
            file_stream.seek(0)
            return await self.fallback_pipeline.ingest_media(
                file_stream, filename, course_id
            )

        modality = self._map_modality(suffix)

        file_stream.seek(0)
        raw_bytes = file_stream.read()

        if not raw_bytes:
            raise ValueError(f"Uploaded file is empty: {filename}")

        if suffix == ".txt":
            text = raw_bytes.decode("utf-8", errors="replace").strip()
            txt_spans = (
                [
                    EvidenceSpan(
                        span_id=str(uuid.uuid4()),
                        lecture_id=lecture_id,
                        hierarchy_level=0,
                        modality_kind="PROSE",
                        content_text=text,
                        page_no=1,
                    )
                ]
                if text
                else []
            )
            if not txt_spans:
                raise ValueError(f"No readable text found in file: {filename}")
            return UnifiedDocumentAST(
                lecture_id=lecture_id,
                course_id=course_id,
                title=filename,
                modality=modality,
                total_spans=len(txt_spans),
                spans=txt_spans,
                raw_markdown=text,
            )

        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix or ".bin") as tmp:
            tmp.write(raw_bytes)
            temp_path = tmp.name

        try:
            spans: List[EvidenceSpan] = []
            if suffix == ".pdf":
                spans = self._extract_pdf_pypdfium_fallback(temp_path, lecture_id)
                if not spans:
                    spans = self._extract_pdf_gemini_ocr(raw_bytes, lecture_id)
            elif suffix in (".docx", ".pptx"):
                doc_ast = self._get_doc_loader().load_document(temp_path)
                spans = self._convert_elements_to_spans(doc_ast.elements, lecture_id)
            elif suffix in (".wav", ".mp3", ".m4a", ".ogg", ".flac"):
                audio_ast = self._get_audio_loader().load_audio(temp_path)
                spans = self._convert_elements_to_spans(audio_ast.elements, lecture_id)
            elif suffix in (".mp4", ".mkv", ".mov", ".avi", ".webm"):
                video_ast = self._get_video_loader().load_video(temp_path)
                spans = self._convert_elements_to_spans(video_ast.elements, lecture_id)
            else:
                file_stream.seek(0)
                return await self.fallback_pipeline.ingest_media(file_stream, filename, course_id)

            if not spans:
                raise ValueError(
                    f"No content could be extracted from {filename}. "
                    "Check the file format, readability, and extraction dependencies."
                )

            raw_md = "\n\n".join(s.content_text for s in spans)
            return UnifiedDocumentAST(
                lecture_id=lecture_id,
                course_id=course_id,
                title=filename,
                modality=modality,
                total_spans=len(spans),
                spans=spans,
                raw_markdown=raw_md,
            )
        finally:
            try:
                os.remove(temp_path)
            except OSError:
                pass


ingestion_mod = importlib.import_module("services.1_ingestion_pipeline.pipeline")
memory_mod = importlib.import_module("services.2_memory_and_pkg.memory_service")
rag_mod = importlib.import_module("services.3_router_and_verifier.rag_engine")
pedagogy_mod = importlib.import_module("services.4_adaptive_pedagogy.pedagogy_coordinator")

gemini_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or ""

_base_ingestion_pipeline = ingestion_mod.IngestionPipeline(gemini_api_key=gemini_key)
ingestion_pipeline = Service1IngestionAdapter(_base_ingestion_pipeline)
memory_service = memory_mod.MemoryService(
    qdrant_url=os.getenv("QDRANT_URL"),
    qdrant_api_key=os.getenv("QDRANT_API_KEY"),
)
llm_adapter = UnifiedLLMAdapter()
rag_engine = rag_mod.RAGEngine(memory_service=memory_service, llm=llm_adapter)
pedagogy_coordinator = pedagogy_mod.PedagogyCoordinator(
    gemini_api_key=gemini_key,
    state_persistence_path=os.path.join(ROOT_DIR, "data", "student_states.json"),
    # add02 gate: COGITOLEARN_ENFORCE_MCQ_GATE=1 verifies every generated
    # MCQ with Service 3's verifier before serving (fail-closed).
    mcq_verifier=(
        rag_engine.verifier
        if os.getenv("COGITOLEARN_ENFORCE_MCQ_GATE") == "1"
        else None
    ),
)
lecture_store: Dict[str, Any] = {}


WORKSPACE_STORE_PATH = os.path.join(ROOT_DIR, "data", "student_workspaces.json")


def _workspace_key(student_id: str, course_id: str) -> str:
    s = (student_id or "default_student").strip()
    c = (course_id or "default_course").strip()
    return f"{s}::{c}"


def load_student_workspace(student_id: str, course_id: str) -> Dict[str, Any]:
    path = Path(WORKSPACE_STORE_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text("{}", encoding="utf-8")
    try:
        data = json.loads(path.read_text(encoding="utf-8") or "{}")
    except Exception:
        data = {}
    key = _workspace_key(student_id, course_id)
    default_ws = {
        "student_id": student_id,
        "course_id": course_id,
        "lectures": [],
        "chat_history": [],
        "summaries": [],
        "assessments": [],
    }
    ws = data.get(key)
    if not isinstance(ws, dict):
        return default_ws
    for k, v in default_ws.items():
        ws.setdefault(k, v)
    return ws


def save_student_workspace(student_id: str, course_id: str, workspace: Dict[str, Any]) -> None:
    path = Path(WORKSPACE_STORE_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        data = json.loads(path.read_text(encoding="utf-8") or "{}") if path.exists() else {}
    except Exception:
        data = {}
    key = _workspace_key(student_id, course_id)
    workspace["student_id"] = student_id
    workspace["course_id"] = course_id
    data[key] = workspace
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def append_workspace_event(
    student_id: str,
    course_id: str,
    section: str,
    payload: Dict[str, Any],
) -> Dict[str, Any]:
    ws = load_student_workspace(student_id, course_id)
    items = ws.setdefault(section, [])
    if isinstance(items, list):
        items.append(payload)
    save_student_workspace(student_id, course_id, ws)
    try:
        store_items = globals().get("lecture_store") or {}
        existing_ids = {str(x.get("lecture_id", "")) for x in (ws.get("lectures") or []) if isinstance(x, dict)}
        existing_names = {str(x.get("filename", "")) for x in (ws.get("lectures") or []) if isinstance(x, dict)}
        for k, v in store_items.items():
            if not isinstance(v, dict):
                continue
            v_course = str(v.get("course_id") or course_id or "")
            if course_id and v_course and v_course != course_id:
                continue
            lid = str(v.get("lecture_id") or k)
            fname = str(v.get("filename") or v.get("title") or lid)
            if lid not in existing_ids and fname not in existing_names:
                ws.setdefault("lectures", []).append({
                    "filename": fname,
                    "course_id": v_course or course_id,
                    "student_id": student_id,
                    "lecture_id": lid,
                    "chunks": v.get("chunks_count") or v.get("chunks") or 0,
                    "preview": str(v.get("full_text") or v.get("text") or v.get("raw_markdown") or "")[:1500],
                })
    except Exception:
        pass
    return ws
