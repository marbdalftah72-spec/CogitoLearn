# 🌟 CogitoLearn: Multimodal Cognitive Architecture & Evidence-Grounded Learning Engine

[![Python Version](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![Pydantic v2](https://img.shields.io/badge/Pydantic-v2-green.svg)](https://docs.pydantic.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Framework-teal.svg)](https://fastapi.tiangolo.com/)
[![Architecture](https://img.shields.io/badge/Architecture-Decoupled%20Micro--Domain-purple.svg)]()

> مشروع مقرر معالجة اللغات الطبيعية (NLP) المتقدم: مساعد تعليمي معرفي متعدد الوسائط يعتمد على الفهرسة الهرمية، والرسوم البيانية المعرفية (PKG)، والتحقق المنطقي والجبري الصارم، ونمذجة إتقان الطالب البايزية.

> **حالة الفرع:** كل الشغل اللي تحت (الخدمات الستة، ومسار الصوت والفيديو، وطبقة الهولوجرام) مدموج ومرفوع على `main`. الفرعين `main` و`feat/unified-cogitolearn` على نفس الـcommit، واللي مكتوب في القسم ٤ متجرّب فعليًا على نفس الحالة دي.

---

## 🏗️ معمارية المنظومة وتقسيم فريق العمل (Team Topology)

تم تقسيم المشروع إلى 5 نطاقات برمجية مستقلة (Decoupled Domain Services) تتخاطب عبر عقود بيانات موحدة (`common.contracts`):

```
CogitoLearn/
├── common/                               # عقود البيانات المركزية الموحدة (Pydantic v2)
│   └── contracts.py
│
├── services/                             # الخدمات المنفصلة (موزعة على أعضاء الفريق)
│   ├── 1_ingestion_pipeline/             # 1. استخالص المستندات (Docling) وتفريغ الوسائط (WhisperX)
│   ├── 2_memory_and_pkg/                 # 2. الفهرسة الهرمية (BGE-M3 + Qdrant) وبناء الرسم المعرفي (PKG)
│   ├── 3_router_and_verifier/            # 3. توجيه الاستعلامات، وتنسيق RAG، وبوابة التحقق (NLI + SymPy)
│   ├── 4_adaptive_pedagogy/              # 4. بنوك أسئلة بلوم، وتشخيص الأخطاء، ونمذجة الطالب (BKT + FSRS)
│   └── 5_ui_and_eval_harness/            # 5. واجهة الاستخدام، واجهات FastAPI، ومحرك التجارب المعيارية
│   └── 6_hologram_layer/                # 6. طبقة الهولوجرام: أفاتار + هرم عرض + محاكي جلسة (اختيارية)
│
├── data/                                 # مجلد بيانات المحاضرات التجريبية
├── configs/                              # إعدادات النظام ومفاتيح التشغيل
└── tests/                                # الاختبارات الآلية المستقلة
```

---

## 👥 مسؤوليات الفريق وتبادل البيانات (Service Contract-First)

| الخدمة | المسؤول | المدخلات (In) | المخرجات (Out) | التقنيات الأساسية |
|---|---|---|---|---|
| **1. Ingestion Pipeline** | Multimodal Engineer | `RawMediaStream` (PDF, Video) | `UnifiedDocumentAST` | Docling, WhisperX, Gemini Vision |
| **2. Memory & PKG** | Vector DB & Graph Engineer | `UnifiedDocumentAST` | `HybridIndex` & `PKG` | BGE-M3, Qdrant, PostgreSQL |
| **3. Router & Verifier** | RAG & Verification Engineer | `Query` + `StudentState` | `VerifiedResponse` | Adaptive Router, mDeBERTa NLI, SymPy |
| **4. Adaptive Pedagogy** | Pedagogy Engineer | `ConceptID` + `EvidenceSpans` | `BloomBank` + `MasteryState` | Bloom Taxonomy, BKT, FSRS-4.5 |
| **5. System & UI** | System Engineer | مخرجات كافة الخدمات | `FastAPI` + Interactive UI | FastAPI, Streamlit, OpenTelemetry |
| **6. Hologram Layer** | Hologram / Hardware | `/rag/chat` من الخدمة ٣ | أفاتار + هرم عرض + `session_log.jsonl` | FastAPI + WebSocket, Three.js |

---

## 🚀 دليل الإعداد السريع (Quickstart)

### 1. استنساخ المستودع وتثبيت المتطلبات:
```bash
git clone https://github.com/marbdalftah72-spec/CogitoLearn.git
cd CogitoLearn
pip install -r requirements.txt
```

### 2. إعداد المتغيرات البيئية:
انسخ الملف النموذجي إلى **جذر المشروع** (السيرفر يقرأ `.env` من الجذر تلقائيًا):
```bash
cp configs/.env.example .env
```
| المتغير | مطلوب؟ | الوظيفة |
|---|---|---|
| `GEMINI_API_KEY` | نعم (أو `GROQ_API_KEY`) | مفتاح Google AI Studio. يُستخدم للتوليد **والـembeddings**. |
| `GEMINI_MODEL` | لا | موديل التوليد في الـRAG/الـsummarize. الافتراضي `gemini-3.5-flash-lite`. |
| `GEMINI_TEXT_MODEL` | لا | موديل توليد أسئلة بلوم وتقييم المقالي. الافتراضي `gemini-3.5-flash-lite`. |
| `GEMINI_EMBED_MODEL` | لا | موديل الـembeddings. الافتراضي `models/gemini-embedding-001`. |
| `WHISPER_MODEL` | لا | موديل تفريغ الصوت في الخدمة ١ (`tiny`/`small`/`medium`). الافتراضي `small`؛ على جهاز بـ2GB RAM استخدم `tiny`. |
| `GROQ_API_KEY` | لا | بديل مجاني للتوليد لو مفيش مفتاح Gemini. |
| `LLM_PROVIDER` | لا | `gemini` أو `groq` لإجبار مزوّد معيّن. |

> **مهم:** موديلات مثل `gemini-1.5-flash` و`gemini-2.5-flash` بقت مقفولة للمفاتيح الجديدة (404)، عشان كده الافتراضي `gemini-3.5-flash-lite`. لو المفتاح مش قادر على `embedContent`، البايبلاين بينزل على embedder محلي (lexical) مع تحذير في اللوج بدل ما يرمي 500، والبحث بيبقى بالكلمات مش بالمعنى.

### 3. مسار تشغيل واحد (كل الخدمات خلف بوابة واحدة):
```bash
cd services/5_ui_and_eval_harness
python -m uvicorn server:app --host 127.0.0.1 --port 8060
```
- فحص سريع: `curl http://127.0.0.1:8060/health` → `{"status":"ok","llm_mode":"gemini"}` (`llm_mode` بيقولك المزوّد الفعلي).
- **اختبار سريع بعد التشغيل** (محاضرة نموذجية موجودة في الريبو):
```bash
curl -s -F "file=@data/samples/sample_lecture.txt" -F "course_id=NLP_101" \
     http://127.0.0.1:8060/ingestion/upload
# خُد lecture_id من الرد وبعدين:
curl -s -X POST http://127.0.0.1:8060/rag/chat -H "Content-Type: application/json" \
     -d '{"question":"Why is attention better than recurrent models?","lecture_id":"<id>"}'
```
- خريطة الخدمات وحالتها: `curl http://127.0.0.1:8060/services`
- **ملاحظة عن التبعيات:** `docling` و`whisperx` و`opencv-python` تقيلة (بتسحب torch) ومحتاجة بس لـDOCX/PPTX والصوت والفيديو. النص وPDF شغالين من غيرها؛ ولو حاولت ترفع حاجة محتاجة حزمة ناقصة بيرجع **503** باسم الحزمة.
- واجهة تجريبية اختيارية: `streamlit run services/5_ui_and_eval_harness/app.py`
- طبقة الهولوجرام: `cd services/6_hologram_layer && python sim/simulate_session.py --url http://127.0.0.1:8060 --lecture-id <id>` (الـgateway لازم يكون شغال)
- **متطلب نظام للصوت/الفيديو:** `ffmpeg` و`ffprobe` لازم يكونوا على `PATH` (الخدمة ١ بتستدعيهم لاستخراج الصوت والإطارات).

### 4. المسارات المتجرّبة فعليًا (بنتيجة مقاسة)

| المسار | الملف | النتيجة |
|---|---|---|
| نص → فهرسة → سؤال | `data/samples/sample_lecture.txt` | 200، إجابة `verified=true` بمصادر `[1,3,2]` |
| PDF → نص (pypdfium2) | `NLP_proposal.pdf` | 200، 5 chunks |
| DOCX → نص (docling) | ملف Word حقيقي | 200، 17 chunk |
| **صوت → نص** (whisperx) | WAV 20 ثانية | **200 في 12 ثانية**، 4 مقاطع `ASR_SPAN` بالنص والزمن، ثم إجابة `verified=true` بمصدر `[1]` |
| **فيديو → نص** (cv2 + ffmpeg + whisperx) | MP4 20 ثانية | **200 في 10 ثوانٍ**، 6 مقاطع: 2 `VIDEO_FRAME` + 4 `ASR_SPAN` |
| نص → صوت | خدمة ٦ (`static/voice.js`) | النطق عبر `speechSynthesis` في المتصفح (عربي/إنجليزي) |

- تشغيل كل الاختبارات: `python -m pytest tests services --ignore=services/1_ingestion_pipeline`
  (خدمة 1 محتاجة `docling` و`Pillow` و`whisperx` عشان تتجمّع أصلًا.)
