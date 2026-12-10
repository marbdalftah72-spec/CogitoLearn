# CogitoLearn — مسار 2 (بالتوازي) — Service 4 End-to-End
التاريخ: 2026-12-08 · الريبو: https://github.com/marbdalftah72-spec/CogitoLearn
هذا المسار لم يلمس `main` ولا أي مسار شغال بالتوازي. كل الشغل هنا ملفات مستقلة فوق نسخة Service 4 v2 المحلية (`~/workspace/cogitolearn_v2`، commit 9715e9e = المنشور على main كـ 2293e08).

## ١) المطلوب والمعمارية — من سجل عمار مع Muse (مؤكد من الملفات والريبو)
المشروع: مساعد تعليمي NLP متعدد الوسائط — 5 خدمات منفصلة تتكلم بعقود موحدة `common/contracts.py` (Pydantic v2، 193 سطر):
| # | الخدمة | مدخل → مخرج | تقنيات |
|---|---|---|---|
|1|`services/1_ingestion_pipeline/`|PDF/Video → `UnifiedDocumentAST`|Docling, WhisperX, Gemini Vision|
|2|`services/2_memory_and_pkg/`|`UnifiedDocumentAST` → HybridIndex + PKG|BGE-M3, Qdrant, PostgreSQL|
|3|`services/3_router_and_verifier/`|Query+StudentState → `VerifiedResponse`|Adaptive Router, mDeBERTa NLI, SymPy|
|4|`services/4_adaptive_pedagogy/`|ConceptID+EvidenceSpans → BloomBank+MasteryState|Bloom, BKT, FSRS — **شغل عمار**|
|5|`services/5_ui_and_eval_harness/`|كل الخدمات → FastAPI + Streamlit UI|FastAPI, Streamlit, OpenTelemetry|

دور عمار الموثق: (أ) Service 4 كاملة v1 (commit 699623e، 2026-11-20) ثم v2 (2293e08، 2026-11-25). (ب) تحويل Notebook زملائه `FINAL__1.ipynb` (32 خلية) لخدمتي 2 و3 إلى 16 ملفًا / 654 سطرًا (commit 2d1d433، 2026-11-23) — تحويل وتنظيم وربط، مش تأليف المحتوى الأصلي.
إضافة الطبيب المشرف: شخصية 3D ناطقة بهولوجرام Pepper's-ghost (هرم شفاف فوق تابلت/موبايل) ومخّها هو Chatbot المشروع الأساسي.

## ٢) إيه اللي كان ناقص / مش شغال — محدد
1. **Ingestion 500 (أُصلح واتدمج):** `services/2_memory_and_pkg/memory_service.py` كان بيخلق Qdrant collection بـ `vector_size=1024` hardcoded، والـ embeddings الفعلية 768 → أول `POST /ingestion/upload` يقع `ValueError: expected dim: 1024, got 768`. الإصلاح في `bge_m3_embedder.py` (`get_embedding_dimension()`) + `qdrant_manager.py` (إعادة خلق collection مختلفة المقاس) — branch `fix/ingestion-500` (9576bfe) واتدمج في main بـ PR #1 / merge 6e219c3 (2026-12-04). التقرير الكامل: `~/workspace/cogitolearn_fix/REPORT.md`.
2. **Service 5 غائبة من نسخة v2 المحلية:** في `cogitolearn_v2` المجلد فيه `README.md` بس — الكود الحقيقي (`server.py`, `api_routes/{ingestion,rag,pedagogy}_router.py`, `streamlit_app/app.py`, `benchmark_runner/eval_harness.py`) موجود فقط في نسخة main الأحدث (commits 0f5efcf و b246e5e «اخر حاجه» من نور). أي دمج للمسارين لازم يبدأ من main الحالي، مش من نسخة v2 المحلية.
3. **اعتماد Gemini في v1 Service 4:** `bloom_engine/mcq_generator.py:38` و `bloom_engine/essay_evaluator.py:48` و `misconception_analyzer/error_diagnoser.py:51` بياخدوا `gemini_api_key` (model `gemini-1.5-flash`). من غير مفتاح بيقعوا على rule-based fallback — شغال، لكن جودة الأسئلة المقالية/التوليد أقل. الـ essay الحتمي البديل موجود في v2: `essay_evaluator_v2.py`.
4. **لا يوجد Session Pipeline واحد من الطرف للطرف في الكود الأصلي:** كل وظيفة موجودة لوحدها في `pedagogy_coordinator.py` (`generate_assessment` L162, `process_mcq_response` L196, `process_essay_response` L268 — ودي بتستخدم EssayEvaluator v1 المعتمد على Gemini، مش v2 — `get_student_mastery` L314, `get_due_reviews` L377, `plan_next_session` L428, `get_unified_student_report` L450)، لكن مفيش دالة واحدة بتنفذ الست وظائف المطلوبة في جلسة واحدة وبتطلع سجل جلسة موحد. **ده اللي اتبنى في المسار ده** (`session_pipeline.py`).
5. **الهولوجرام / الأفاتار (غير مكتمل):** الصفحة الحية الحالية Anam — 30 دقيقة/شهر مجانًا بس؛ خطة السيرفر الخاص على GPU مؤجر بالساعة (Lightning AI) متفق عليها من 2026-12-05 ولسه ما اتبنتش؛ SadTalker فشل 8 مرات، والموثّق شغال هو تحية MuseTalk قصيرة + بنك 60 سؤال/فيديو offline. ممنوع تبديل صفحة Anam الحية بصفحة بنك-بس من غير اختبار وموافقة عمار الصريحة.
6. **RAG chat من غير مفتاح LLM:** `POST /rag/chat` بيرجع 400 `No LLM API key configured` بالتصميم — مش باج، لكنه يعني إن أي ديمو chat حي محتاج `GOOGLE_API_KEY` في `configs/.env` (القالب: `configs/.env.example`).

## ٣) شغل المسار ده (جديد، 2026-12-08)
- `session_pipeline.py` — جلسة كاملة حتمية offline (من غير أي مفتاح موديل): توليد بنك بلوم 5 مستويات × مفهومين = 10 MCQ + سؤال مقالي، تصحيح MCQ + مقالي v2، تحديث BKT لكل مفهوم، جدولة مراجعة FSRS لكل مفهوم، تشخيص مفهوم خاطئ بثقة، خطة جلسة جاية من رسم المتطلبات، + تقرير موحد. الناتج الفعلي في `session_result.json`.
- `test_session_pipeline.py` — هارنس pytest: 7 اختبارات (واحد لكل وظيفة من الست + سلامة التقرير).
- `RUN_LOG.txt` — نتائج التشغيل الفعلية كما حدثت.

### نتائج التشغيل الفعلي (2026-12-08)
- اختبارات Service 4 v2 الأصلية: **105 passed** (`pytest services/4_adaptive_pedagogy/tests -q`، 3.09s).
- Pipeline: ‏10 MCQ على 5 مستويات بلوم، تصحيح 5/10 (النص المكتوب في اله
...[truncated 1206 chars]
