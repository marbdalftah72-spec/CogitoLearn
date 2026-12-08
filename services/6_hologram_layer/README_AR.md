# طبقة الهولوجرام — الأجزاء الخمسة (CogitoLearn)

الملف ده بيغطي المرحلة اللي وزعتها يمنى في «Project NLP Cogitolearn Hologram.pdf»
(٢/١٢/٢٠٢٦، خطة ٤ أيام). الخمس أجزاء وأصحابها زي ما هي مكتوبة في الجدول:

| # | الجزء | المسؤول | الأيام | حالة التنفيذ هنا |
|---|---|---|---|---|
| ١ | 3D Avatar | Mohamed | 5 | متعمل: شخصية تعمل في المتصفح بتعبيرات وحالة كلام + مسار تحميل VRM جاهز |
| ٢ | Hologram Display | Mohamed Alaa | 5-6 | متعمل: صفحة بأربع نسخ في الاتجاهات الأربعة، خلفية سوداء، قلب رأسي للانعكاس، معايرة على الأرض |
| ٣ | Voice & Live Conversation | Nour | 5-7 | متعمل: ميكروفون + تحويل كلام لنص + نطق + حالات Listening/Thinking/Speaking + مقاطعة + أخطاء |
| ٤ | CogitoLearn RAG Integration | Ammar | 5-7 | متعمل: عميل FastAPI على /rag/chat مع مصادر وامتناع + وضع mock |
| ٥ | Final Integration + Setup + Testing | Yomna | 5-8 | متعمل: ناقل WebSocket واحد + محاكي جلسة + اختبار آلي + شيك ليست التجميع |

## التشغيل السريع

```bash
pip install fastapi "uvicorn[standard]" pydantic requests
# ديمو من غير أي عتاد (إجابات تجريبية):
HOLOGRAM_MOCK=1 python -m hologram.server
# أو مع الباك-إند الحقيقي (الخدمة ٥):
COGITO_GATEWAY_URL=http://127.0.0.1:8000 python -m hologram.server
```

الصفحات: `/static/voice.html` · `/static/avatar.html` · `/static/hologram.html` · `/static/integration.html`

اختبارات: `python -m pytest tests -q` — واختبار دخان: `python sim/smoke_test.py`
ومحاكي جلسة كاملة من غير عتاد: `python sim/simulate_session.py --mock`

## الربط

```
مستخدم ──صوت──> voice.js ──نص──> /api/ask ──> HologramSession ──> RAGClient ──> gateway الخدمة ٥
                                              │                                   (/rag/chat → الخدمة ٣ → ٢)
                                              └── WebSocket /ws ──> avatar.js (تعبير)
                                                                 └──> hologram.html (الحالة)
```

* الهاردوير مع نفسه: الصوت والأفاتار والشاشة كلهم على ناقل واحد (`/ws`)، فأي جزء بيغيّر حالته
  الباقي بيعرف في نفس اللحظة، ومفيش جزء بيتكلم مع التاني مباشرة.
* الهاردوير مع السوفتوير: `RAGClient` هو النقطة الوحيدة اللي بتكلم الباك-إند، وبيعيد استخدام
  نفس عقد الخدمة ٥ (`question` + `lecture_id` → `answer` + `sources` + `abstained`).
  الخدمة ٤ (شغل عمار) مبتتلمسش من هنا: الأسئلة والتصحيح بيروحوا للـgateway زي ما هو.

## اللي محتاج عتاد أو أصل (والبديل اللي شغال دلوقتي)

| المطلوب | البديل الشغال |
|---|---|
| ملف شخصية `.vrm` من محمد | شخصية احتياطية مبنية بالكود بنفس التعبيرات؛ أول ما تحط `static/assets/avatar.vrm` افتح `avatar.html?vrm=assets/avatar.vrm` |
| تابلت + هرم أكريليك | صفحة الشاشة بتشتغل على أي متصفح؛ أبعاد القص من `python -m hologram.pyramid --width 240 --height 160` |
| ميكروفون ونطق عربي | خانة كتابة بديلة + تحذير واضح في الواجهة؛ المسار نفسه واحد |
| مفتاح Gemini للـgateway | `HOLOGRAM_MOCK=1` بيرد بإجابات تجريبية بنفس الشكل (بما فيها الامتناع) |

تفاصيل التجميع الفيزيائي: `setup/ASSEMBLY.md`. تفاصيل تسليم كل واحد: مجلد `handoff/`.
