from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from common.contracts import MCQQuestion, EssayQuestion, PKGConcept, ConceptType, EvidenceSpan
from api_routes.services_registry import pedagogy_coordinator, lecture_store

router = APIRouter(prefix="/pedagogy", tags=["Pedagogy"])


class QuizGenerationRequest(BaseModel):
    lecture_id: str
    concept_id: Optional[str] = None
    include_essay: bool = True
    questions_per_bloom_level: int = 1


class MCQSubmissionRequest(BaseModel):
    student_id: str
    question: MCQQuestion
    selected_option_id: str


class EssaySubmissionRequest(BaseModel):
    student_id: str
    question: EssayQuestion
    student_answer: str


def _coerce_spans(raw_spans):
    """The ingestion route stores spans as plain dicts; Service 4 engines expect
    EvidenceSpan models, so convert them before handing them over."""
    spans = []
    for span in raw_spans or []:
        if isinstance(span, EvidenceSpan):
            spans.append(span)
            continue
        if not isinstance(span, dict):
            continue
        data = dict(span)
        data.setdefault("content_text", data.get("text", ""))
        data.setdefault("page_no", data.get("page_number"))
        allowed = {key: value for key, value in data.items() if key in EvidenceSpan.model_fields}
        try:
            spans.append(EvidenceSpan(**allowed))
        except Exception:
            continue
    return spans


def _coerce_concepts(raw_concepts):
    concepts = []
    for concept in raw_concepts or []:
        if isinstance(concept, dict):
            allowed = {key: value for key, value in concept.items() if key in PKGConcept.model_fields}
            try:
                concept = PKGConcept(**allowed)
            except Exception:
                continue
        concepts.append(concept)
    return concepts


@router.post("/generate-quiz")
def generate_quiz(req: QuizGenerationRequest):
    lecture_data = lecture_store.get(req.lecture_id)
    if not lecture_data:
        raise HTTPException(status_code=404, detail="Lecture not found in active session store.")

    concepts = _coerce_concepts(lecture_data.get("concepts", []))
    spans = _coerce_spans(lecture_data.get("spans", []))

    if concepts:
        target_concept = next(
            (c for c in concepts if c.concept_id == req.concept_id),
            concepts[0],
        )
    else:
        target_concept = PKGConcept(
            concept_id=f"concept_{req.lecture_id}",
            course_id=lecture_data.get("course_id", "NLP_101"),
            name_en=lecture_data.get("title", "General Concept"),
            name_ar=lecture_data.get("title", "مفهوم عام"),
            concept_type=ConceptType.DEFINITION,
        )

    try:
        assessment = pedagogy_coordinator.generate_assessment(
            concept=target_concept,
            evidence_spans=spans,
            include_essay=req.include_essay,
            questions_per_bloom_level=req.questions_per_bloom_level,
        )
        return assessment.model_dump()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/submit-mcq")
def submit_mcq(req: MCQSubmissionRequest):
    try:
        feedback = pedagogy_coordinator.process_mcq_response(
            student_id=req.student_id,
            question=req.question,
            selected_option_id=req.selected_option_id,
        )
        return feedback.model_dump()
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/submit-essay")
def submit_essay(req: EssaySubmissionRequest):
    try:
        feedback = pedagogy_coordinator.process_essay_response(
            student_id=req.student_id,
            question=req.question,
            student_answer=req.student_answer,
        )
        return feedback.model_dump()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/dashboard/{student_id}")
def get_dashboard(student_id: str):
    try:
        dashboard = pedagogy_coordinator.get_student_dashboard(student_id)
        return dashboard.model_dump()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/due-reviews/{student_id}")
def get_due_reviews(student_id: str):
    try:
        due = pedagogy_coordinator.get_due_reviews(student_id)
        return [item.model_dump() for item in due]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/report/{student_id}")
def get_unified_report(student_id: str, lecture_id: Optional[str] = None):
    try:
        lecture_data = lecture_store.get(lecture_id) if lecture_id else None
        concepts = lecture_data.get("concepts") if lecture_data else None
        edges = lecture_data.get("edges") if lecture_data else None

        report = pedagogy_coordinator.get_unified_student_report(
            student_id=student_id,
            pkg_concepts=concepts,
            pkg_edges=edges,
        )
        return report.model_dump()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))