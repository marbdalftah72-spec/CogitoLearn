from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from api_routes.services_registry import ingestion_pipeline, memory_service, lecture_store

router = APIRouter(prefix="/ingestion", tags=["Ingestion"])


@router.post("/upload")
async def upload_lecture(
    file: UploadFile = File(...),
    course_id: str = Form(default="NLP_101"),
):
    try:
        doc_ast = await ingestion_pipeline.ingest_media(
            file_stream=file.file,
            filename=file.filename,
            course_id=course_id,
        )

        full_text = "\n".join(span.text for span in doc_ast.spans if getattr(span, "text", None))
        indexed_chunks, concepts, edges = memory_service.process_and_index_text(
            text=full_text,
            lecture_id=doc_ast.lecture_id,
        )

        lecture_store[doc_ast.lecture_id] = {
            "title": doc_ast.title,
            "modality": doc_ast.modality,
            "spans": doc_ast.spans,
            "concepts": concepts,
            "edges": edges,
        }

        return {
            "lecture_id": doc_ast.lecture_id,
            "title": doc_ast.title,
            "modality": doc_ast.modality,
            "indexed_chunks": indexed_chunks,
            "concepts": [c.model_dump() for c in concepts],
            "edges_count": len(edges),
            "spans": [span.model_dump() for span in doc_ast.spans],
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))