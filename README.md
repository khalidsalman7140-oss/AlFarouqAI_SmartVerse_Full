# AlFarouqAI SmartVerse · 1.0.0

**المؤلف والمالك: خالد أحمد مسعد سلمان / Khaled Ahmad Masad Salman**

منصة عربية تربط متصفحات الهواتف بخادم Python. تبدأ قاعدة البيانات فارغة؛ لا توجد أجهزة أو مواقع تجريبية مزروعة. الاختبارات البرمجية تستخدم قواعد منفصلة ومؤقتة. لا أجهزة أو مفاتيح API مدفوعة.

## Windows · PowerShell

ثبّت Python 3.12، فك الحزمة على الكمبيوتر وافتح المجلد في PowerShell. لا حاجة إلى تفعيل البيئة:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

اختر كلمة مرور محلية قوية لا تقل عن 14 حرفًا عند الطلب، ثم افتح `http://127.0.0.1:8000`. استخدم الكلمة نفسها بعد كل تشغيل ما لم ترد تغييرها وإبطال جلسات الإدارة القديمة. `setup.ps1` يجمع أول أمرين. لتهيئة القاعدة دون بدء الخدمة نفّذ `run.py --init-only` بالمفسر نفسه. عند انشغال المنفذ استخدم `--port 8080`. لينوكس: `python3 -m venv .venv` ثم `.venv/bin/python -m pip install -r requirements.txt` ثم `.venv/bin/python run.py`.

**من الهاتف، لا تستخدم localhost أو HTTP على عنوان Wi‑Fi.** راجع `docs/DEMO_AR.md` لإعداد HTTPS المحلي بشهادة موثوقة، أو استخدم النشر المجاني في `docs/RENDER_AR.md`. افتح اللوحة بعنوان الشبكة نفسه قبل إنشاء QR. التحميل الأول للتبعيات يحتاج إنترنت؛ التشغيل المحلي بعد ذلك لا يحتاج مزود خرائط أو نموذجًا عن بعد.

## الاختبارات

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe tests/browser_e2e.py
.\.venv\Scripts\python.exe tests/load_sim.py
```

على Linux قد تحتاج `playwright install-deps chromium`. اختبارات PostgreSQL تقبل `SV_TEST_DATABASE_URL` فقط لقاعدة تجريبية تحمل لاحقة `_test`؛ **تحذف جداول المشروع فيها**. لا تستخدم قاعدة فعلية. مسار مخطط API: `/api/openapi.json`. مقاييس التشغيل: `/api/health` واللوحة. يُدعم عامل خادم واحد فقط في هذا الإصدار.

## تنظيم الملفات
`app/` الخادم والبيانات والأمن والقواعد والتحليل، `web/` واجهة الإدارة وجامع الهاتف والمخططات، `tests/` الوحدة والتكامل والمتصفح والحمل، `docs/` البحث ودليل النشر والعرض، `evidence/` السجلات واللقطات، `render.yaml` و`.env.example` للإعداد. لا ترفع `.env` أو قاعدة SQLite أو الشهادات والمفاتيح.
