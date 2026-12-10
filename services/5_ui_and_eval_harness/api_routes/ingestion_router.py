import inspect
import io
import os
import tempfile
import traceback
from typing import Any, Dict

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from api_routes.services_registry import (
    ingestion_pipeline,
    lecture_store,
    memory_service,
)

router = APIRouter(prefix="/ingestion", tags=["Ingestion"])


def _to_dict(item: Any) -> Dict[str, Any]:
    if hasattr(item, "model_dump"):
        return item.model_dump()
    return dict(item)


def _span_to_dict(span: Any) -> Dict[str, Any]:
    # the AST uses content_text / page_no, the UI expects text / page_number
    data = _to_dict(span)
    data.setdefault("text", data.get("content_text", ""))
    data.setdefault("page_number", data.get("page_no"))
    return data


def _pick_kwargs(func: Any, available: Dict[str, Any]) -> Dict[str, Any]:
    # keep only the arguments the target function actually accepts,
    # and fail early with a clear message if a required one is missing
    sig = inspect.signature(func)
    kwargs = {name: available[name] for name in sig.parameters if name in available}

    missing = [
        name
        for name, p in sig.parameters.items()
        if p.default is inspect.Parameter.empty
        and p.kind in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY)
        and name not in kwargs
    ]
    if missing:
        raise ValueError(f"{func.__qualname__} requires {missing}. Signature: {sig}")
    return kwargs


@router.post("/upload")
async def upload_lecture(
    file: UploadFile = File(...),
    course_id: str = Form(default="NLP_101"),
) -> Dict[str, Any]:
    filename = file.filename or "lecture.pdf"
    content_type = file.content_type or "application/octet-stream"
    suffix = os.path.splitext(filename)[1].lower()

    allowed_extensions = {
        ".pdf", ".docx", ".pptx", ".txt", ".md",
        ".mp3", ".wav", ".m4a", ".ogg", ".flac",
        ".mp4", ".mkv", ".mov", ".avi", ".webm",
    }

    if suffix not in allowed_extensions:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file extension: {suffix or 'none'}",
        )

    tmp_path = None

    try:
        content = await file.read()
        if not content:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")

        # some ingesters want a path on disk, so keep a temp copy around
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(content)
            tmp_path = tmp.name

        ingest_args = _pick_kwargs(
            ingestion_pipeline.ingest_media,
            {
                "file_stream": io.BytesIO(content),
                "course_id": course_id,
                "file_bytes": content,
                "content": content,
                "data": content,
                "filename": filename,
                "file_name": filename,
                "title": filename,
                "mime_type": content_type,
                "content_type": content_type,
                "file_path": tmp_path,
                "path": tmp_path,
            },
        )

        doc_ast = ingestion_pipeline.ingest_media(**ingest_args)
        if inspect.isawaitable(doc_ast):
            doc_ast = await doc_ast

        raw_spans = (
            getattr(doc_ast, "spans", None)
            or getattr(doc_ast, "blocks", None)
            or getattr(doc_ast, "elements", None)
            or []
        )
        spans_list = [_span_to_dict(s) for s in raw_spans]

        full_text = (
            getattr(doc_ast, "full_text", "")
            or getattr(doc_ast, "raw_markdown", "")
            or "\n\n".join(s.get("text", "") for s in spans_list if s.get("text"))
        )

        if not full_text.strip():
            raise HTTPException(
                status_code=422,
                detail="No text could be extracted from this file",
            )

        # no spans returned: split the text into paragraphs so the UI has something to show
        if not spans_list:
            paragraphs = [p.strip() for p in full_text.split("\n\n") if p.strip()]
            spans_list = [
                {"span_id": f"p_{i + 1}", "page_number": 1, "text": p}
                for i, p in enumerate(paragraphs)
            ]

        index_args = _pick_kwargs(
            memory_service.process_and_index_text,
            {
                "text": full_text,
                "lecture_id": doc_ast.lecture_id,
                "course_id": course_id,
            },
        )
        indexed_chunks, concepts, edges = memory_service.process_and_index_text(**index_args)

        lecture_store[doc_ast.lecture_id] = {
            "title": doc_ast.title,
            "course_id": course_id,
            "modality": doc_ast.modality,
            "full_text": full_text,
            "spans": spans_list,
            "concepts": concepts,
            "edges": edges,
        }

        return {
            "lecture_id": doc_ast.lecture_id,
            "title": doc_ast.title,
            "modality": doc_ast.modality,
            "indexed_chunks": indexed_chunks,
            "concepts": [_to_dict(c) if hasattr(c, "model_dump") else c for c in concepts],
            "edges_count": len(edges),
            "spans": spans_list,
        }

    except HTTPException:
        raise
    except Exception as exc:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(exc))
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)