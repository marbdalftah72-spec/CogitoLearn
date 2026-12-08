# تسليم كل جزء — المطلوب من ملف يمنى واللي اتعمل

## ١) 3D Avatar — Mohamed (يوم ٥)
المطلوب: شخصية VRM نص جسم، تجربتها، تجهيز التعبيرات وحالات الكلام، تشغيلها بـ Three.js
و three-vrm، اختبار الحركة، وتسليم الملف + صفحة Web + توثيق.
المنفَّذ: `static/avatar.html` + `avatar.js` (شخصية بديل شغالة فورًا، تعبيرات، حركة فم).
مسار الـVRM جاهز: `avatar.html?vrm=assets/avatar.vrm`. الباقي: ملف الـVRM وربط blendShapes.

## ٢) Hologram Display — Mohamed Alaa (يوم ٥-٦)
المطلوب: صفحة HTML، الشخصية ٤ مرات للأربع جهات، ضبط على شاشة التابلت، تجربة الهرم،
الإضاءة والخلفية. المنفَّذ: `static/hologram.html` + `hologram.js` (أربع نسخ مدارة ومقلوبة
رأسياً، معايرة على الأرض، إرشادات القاعدة). الباقي: ضبط الإضاءة على التابلت.

## ٣) Voice & Live Conversation — Nour (يوم ٥-٧)
المطلوب: ميكروفون وصلاحيات، كلام→نص، TTS، دورة محادثة، تشغيل الرد، مقاطعة، حالات، أخطاء.
المنفَّذ: `static/voice.html` + `voice.js` بالكامل + بديل كتابة. الباقي: Gemini Live اختياري.

## ٤) CogitoLearn RAG Integration — Ammar (يوم ٥-٧)
المطلوب: مراجعة الباك-إند، تحديد الـendpoint، تجهيز FastAPI، استقبال سؤال، ربطه بالـretrieval
و LLM، إرجاع إجابة + مصادر، امتناع عند غياب الدليل، توثيق واختبار.
المنفَّذ: `hologram/rag_client.py` + `/api/ask` في `hologram/server.py` + وضع mock + اختبار
عقد HTTP. ملمستش كود الخدمة ٤.

## ٥) Final Integration + Setup + Testing — Yomna (يوم ٥-٨)
المطلوب: استلام واختبار الأجزاء، تجربة كاملة وحصر أخطاء، تجميع الأربعة، وتركيب الهرم.
المنفَّذ: ناقل WebSocket واحد، `orchestrator.py`، `static/integration.html` (اختبار آلي +
شيك ليست ٧ خطوات)، `sim/simulate_session.py`، `setup/ASSEMBLY.md`.
