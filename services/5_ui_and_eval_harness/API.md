# توثيق API — CogitoLearn Gateway

هذا الملف يوثّق الـ endpoints اللي الواجهة (Service 5) والهولوجرام بيكلموا بيها الـ backend.
كل الأمثلة هنا **من تشغيل حقيقي** للسيرفر، والردود منسوخة كما رجعت فعلًا.

## التشغيل

```bash
pip install -r requirements.txt
uvicorn services/5_ui_and_eval_harness/server:app --host 0.0.0.0 --port 8000
```

السيرفر بيقرأ المفاتيح من `.env` في جذر المشروع أو من متغيّرات البيئة:

| المتغيّر | الاستخدام |
|---|---|
| `GEMINI_API_KEY` أو `GOOGLE_API_KEY` | توليد الإجابات + embeddings |
| `GROQ_API_KEY` | توليد الإجابات (بديل Gemini) |
| `STRICT_PROVIDER=1` | يمنع الوضع الأوفلاين ويرجّع 400 لو مفيش مفتاح |
| `QDRANT_URL` / `QDRANT_API_KEY` | مخزن المتجهات (من غيرهم بيشتغل in-memory) |

من غير أي مفتاح، السيرفر بيدخل **الوضع الأوفلاين**: استرجاع لفظي (مطابقة كلمات مش معاني) وإجابات استخراجية من نصوص المحاضرات. الرد بيقول ده في `/health` عن طريق `llm_mode: "offline"`.

---

## 1) `GET /health`

```json
{"status":"ok","service":"cogitolearn-gateway","llm_mode":"offline"}
```

`llm_mode` بيقول الوضع الشغّال: `offline` لما مفيش مفتاح، وغير كده اسم المزوّد.

---

## 2) `GET /rag/index`

عدد القطع (chunks) في الفهرس وأسماء المحاضرات المفهرسة. بيتأكد منه الهولوجرام قبل ما يسأل.

```bash
curl http://127.0.0.1:8000/rag/index
```

```json
{"chunks":7,"lectures":["lec_b","sample_lecture"]}
```

---

## 3) `POST /rag/chat` — سؤال الطالب

### المدخلات (JSON)

| الحقل | النوع | مطلوب | الوصف |
|---|---|---|---|
| `question` | string | نعم | سؤال الطالب، عربي أو إنجليزي |
| `lecture_id` | string | لا (افتراضي `"default"`) | المحاضرة المطلوب الإجابة منها. القيمة `"default"` معناها البحث في كل الفهرس |

### المخرجات (200)

| الحقل | النوع | الوصف |
|---|---|---|
| `route` | string | المسار اللي اختاره الموجّه: `qa` / `summarize_topic` / `summarize_all` / `out_of_scope` |
| `answer` | string | نص الإجابة، أو نص الامتناع |
| `verified` | bool \| null \| string | `true` لو الإجابة متحققة من النص، `false` لو التحقق رفضها، `null` لو مفيش إجابة، `"skipped (full lecture)"` في التلخيص الكامل |
| `score` | number | درجة التحقق (موجود عند `verified: true`) |
| `sources` | array | أرقام قطع الأدلة داخل المحاضرة، أو `["all"]` في التلخيص الكامل، أو `[]` عند الامتناع |
| `source_details` | array | تفصيل كل قطعة دليل: `lecture_id` و`chunk_id` و`score` و`snippet` (أول 180 حرف من النص) |
| `abstained` | bool | `true` لو النظام امتنع عن الإجابة |
| `abstain_reason` | string \| null | `out_of_scope` أو `no_evidence` أو `not_grounded` |
| `cached` | bool | `true` لو الرد جاي من كاش الطلبات المتكررة |

### مثال 1: سؤال له دليل في المحاضرة

```bash
curl -X POST http://127.0.0.1:8000/rag/chat \
  -H 'Content-Type: application/json' \
  -d '{"question":"Why is attention better than recurrent models for long sentences?","lecture_id":"sample_lecture"}'
```

```json
{"route":"qa","answer":"Attention is fully parallel over positions, so training uses the hardware far better than a recurrent loop. Attention memory grows with the square of the sequence length, so very long documents need chunking or approximate attention. Lecture 7: Attention and Contextual Representations Recurrent models compress an entire sentence into one hidden state.","verified":true,"score":10.0,"sources":[3,1,2],"source_details":[{"lecture_id":"sample_lecture","chunk_id":3,"score":0.3003,"snippet":"coreference. The heads are concatenated and projected back to the model dimension. The advantages are clear. Attention is fully parallel over positions, so training uses the hardwa..."},{"lecture_id":"sample_lecture","chunk_id":1,"score":0.2394,"snippet":"Lecture 7: Attention and Contextual Representations Recurrent models compress an entire sentence into one hidden state. That bottleneck makes long-range dependencies hard to learn,..."},{"lecture_id":"sample_lecture","chunk_id":2,"score":0.2367,"snippet":"in a single step instead of walking through it. Self-attention has three projections: queries, keys and values. The dot product of a query with all keys gives the attention scores,..."}],"abstained":false,"abstain_reason":null,"cached":false}
```

### مثال 2: تلخيص المحاضرة كلها

```bash
curl -X POST http://127.0.0.1:8000/rag/chat \
  -H 'Content-Type: application/json' \
  -d '{"question":"لخص المحاضرة كلها","lecture_id":"lec_b"}'
```

```json
{"route":"summarize_all","answer":"- Lecture 9: Optimisation and Gradient Descent Gradient descent updates the weights of a network by moving them against the gradient of the loss.\n- The learning rate controls the size of that step: too large and training diverges, too small and it never converges.\n- Stochastic gradient descent estimates the gradient from a small batch of examples instead of the whole dataset.\n- The noise makes the updates cheaper and sometimes helps escape sharp minima.","verified":"skipped (full lecture)","sources":["all"],"source_details":[],"abstained":false,"abstain_reason":null,"cached":false}
```

### مثال 3: طلب متكرر (الكاش)

نفس السؤال بنفس `lecture_id` مرتين: الرد التاني بيرجع `"cached":true` وبنفس المحتوى.

```json
{"route":"qa","verified":true,"cached":true}
```

الكاش dict داخل العملية، مفتاحه `lecture_id + question`، بيتخزن فيه الردود المتحققة بس، ومش بيتحفظ على القرص (بيتمسح مع إعادة تشغيل السيرفر).

---

## 4) الامتناع — الحالات الثلاث

| الحالة | إمتى | `abstain_reason` |
|---|---|---|
| سؤال بره المحاضرات (تحية، كلام عام) | الموجّه صنّفه `out_of_scope` | `out_of_scope` |
| مفيش دليل مسترجع من المحاضرة | مفيش قطعة عدّت حد التشابه | `no_evidence` |
| فيه دليل لكن الإجابة مش مدعومة بيه | المتحقق رفض الإجابة مرتين | `not_grounded` |

كل الحالات بترجع **HTTP 200** مع نص الامتناع، مش خطأ. يعني الهولوجرام يقدر ينطق نص الامتناع عادي.

**تحية (`out_of_scope`):**

```bash
curl -X POST http://127.0.0.1:8000/rag/chat -H 'Content-Type: application/json' -d '{"question":"hi","lecture_id":"sample_lecture"}'
```

```json
{"route":"out_of_scope","answer":"أنا مساعد أكاديمي، اسألني عن محتوى المحاضرة أو اطلب تلخيص. / I can only help with lecture content.","verified":null,"sources":[],"source_details":[],"abstained":true,"abstain_reason":"out_of_scope","cached":false}
```

**سؤال مالوش دليل في المحاضرة المحددة (`no_evidence`):**

```bash
curl -X POST http://127.0.0.1:8000/rag/chat -H 'Content-Type: application/json' -d '{"question":"How does Adam scale the gradient per parameter?","lecture_id":"sample_lecture"}'
```

```json
{"route":"qa","answer":"المعلومة دي مش موجودة في المحاضرة. / The information is not available in the lecture.","verified":null,"sources":[],"source_details":[],"abstained":true,"abstain_reason":"no_evidence","cached":false}
```

نفس السؤال بالظبط على المحاضرة اللي فيها الإجابة (`lec_b`) بيرجع إجابة متحققة بمصادرها:

```json
{"route":"qa","answer":"Adam keeps a running average of the gradient and of its square, then divides the first by the square root of the second. That per-parameter scaling is why That per-parameter scaling is why Adam works well when features have very different scales.","verified":true,"score":10.0,"sources":[1,2],"source_details":[{"lecture_id":"lec_b","chunk_id":1,"score":0.3206,"snippet":"Lecture 9: Optimisation and Gradient Descent Gradient descent updates the weights of a network by moving them against the gradient of the loss. The learning rate controls the size ..."},{"lecture_id":"lec_b","chunk_id":2,"score":0.2382,"snippet":"and of its square, then divides the first by the square root of the second. That per-parameter scaling is why Adam works well when features have very different scales. Learning rat..."}],"abstained":false,"abstain_reason":null,"cached":false}
```

> ملاحظة على الوضع الأوفلاين: الإجابة بتتجمّع من جُمل النص المسترجع، فممكن تتكرر جملة زي المثال فوق. مع مفتاح حقيقي نفس المسار بيولّد إجابة مصاغة.

---

## 5) أكواد الأخطاء

| الكود | إمتى | شكل الرد |
|---|---|---|
| `400` | مفيش مفتاح و`STRICT_PROVIDER=1` | `{"detail":"No LLM API key configured. Set GEMINI_API_KEY (or GOOGLE_API_KEY) or GROQ_API_KEY in a .env file at the project root or in your environment variables."}` |
| `422` | حقل مطلوب ناقص | `{"detail":[{"type":"missing","loc":["body","question"],"msg":"Field required","input":{}}]}` |
| `503` | مشكلة في الـ embedding أو مزوّد الـ LLM (مش في الطلب) | `{"detail":"RAG backend unavailable: <السبب>"}` |

`400` و`422` اتقاسوا فعلًا على السيرفر. `503` هو نفس المسار اللي كان بيرجّع `500` قبل الإصلاح، وبقى بيشرح السبب بدل ما يبلع الاستثناء.

---

## 6) `GET /rag/summarize?lecture_id=...`

تلخيص كامل لمحاضرة واحدة، من غير سؤال. نفس حقول `/rag/chat` مع `route: "summarize_all"` و`verified: "skipped (full lecture)"` و`sources: ["all"]`. لو المحاضرة مفيهاش نص ولا قطع: `400`.

```bash
curl "http://127.0.0.1:8000/rag/summarize?lecture_id=lec_b"
```

```json
{"route":"summarize_all","answer":"- Lecture 9: Optimisation and Gradient Descent Gradient descent updates the weights of a network by moving them against the gradient of the loss.\n- The learning rate controls the size of that step: too large and training diverges, too small and it never converges.\n- Stochastic gradient descent estimates the gradient from a small batch of examples instead of the whole dataset.\n- The noise makes the updates cheaper and sometimes helps escape sharp minima.","verified":"skipped (full lecture)","sources":["all"],"cached":false}
```

---

## 7) `POST /ingestion/upload` — رفع محاضرة وفهرستها

`multipart/form-data`: `file` (المطلوب) + `course_id` (اختياري، افتراضي `NLP_101`).
بيرجع `lecture_id` جديد لازم العميل يحتفظ بيه ويبعته في `/rag/chat`.

```bash
curl -X POST http://127.0.0.1:8000/ingestion/upload \
  -F "file=@data/raw_lectures/sample_lecture.txt;type=text/plain" \
  -F "course_id=NLP_101"
```

```json
{"lecture_id":"49f491a2-16d3-4ebd-90d3-04b4bf203522","title":"sample_lecture.txt","modality":"SLIDES","indexed_chunks":5,"concepts":[],"edges_count":0,"spans":[{"span_id":"b81891ea-858f-474f-add1-76c873c25299","lecture_id":"49f491a2-16d3-4ebd-90d3-04b4bf203522","hierarchy_level":0,"modality_kind":"PROSE","content_text":"Lecture 7: Attention and Contextual Representations\n\nRecurrent models..."}]}
```

ملاحظة: كل رفع بيرجع `lecture_id` جديد، ورفع نفس الملف تاني بيفهرس نسخة تانية (مفيش إزالة تكرار). لو عايز تحدّث محاضرة، امسح قطعها القديمة من المخزن الأول.

---

## 8) نطاق المحاضرة (lecture scoping)

`lecture_id` مش مجرد تسمية: بيتنقل للاسترجاع كفلتر على `lecture_id` في الـ payload، فالإجابة بتتبني من قطع المحاضرة المطلوبة بس. لو المخزن تجاهل الفلتر لأي سبب، طبقة الـ engine بتشيل القطع اللي من محاضرة تانية قبل التوليد.

الدليل من تشغيل بمحاضرتين مفهرستين مع بعض (`sample_lecture` و`lec_b`):

| الطلب | النتيجة |
|---|---|
| سؤال عن Adam مع `lecture_id="sample_lecture"` | امتناع `no_evidence` |
| نفس السؤال مع `lecture_id="lec_b"` | إجابة، وكل `source_details[].lecture_id` = `lec_b` |
| نفس السؤال مع `lecture_id="default"` | إجابة من الفهرس كله (نفس نتيجة `lec_b` لأنها المحاضرة الوحيدة اللي فيها الموضوع) |

---

## 9) حدود معروفة

- **الوضع الأوفلاين** (من غير مفتاح): استرجاع لفظي مش دلالي، وإجابات استخراجية. الأسئلة اللي بتعيد صياغة السؤال بكلمات مختلفة ممكن متلاقيش دليل. التصنيف `out_of_scope` في الوضع ده بيتحدد من كلمات التحية، وأي سؤال بره الموضوع بيتمسك بعدين كـ`no_evidence`.
- **لغة الإجابة** في الوضع الأوفلاين مش مضمونة تتبع لغة السؤال، لأنها جُمل منسوخة من المحاضرة.
- **الكاش** في الذاكرة بس، وبيمسح مع إعادة التشغيل.
- **الفهرس** in-memory لو مفيش `QDRANT_URL`، وبيتمسح مع إعادة تشغيل السيرفر.
- **`verified`** في الوضع الأوفلاين درجة تطابق لفظي بين الإجابة والدليل، مش تحقق دلالي كامل.
