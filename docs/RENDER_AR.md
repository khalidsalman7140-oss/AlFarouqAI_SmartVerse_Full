# Render المجاني وخيارات حفظ البيانات

النشر العام لم يُنفّذ؛ لم تُستخدم صلاحيات أو حساب نشر. تحقق من الخطة في حسابك قبل المتابعة. تطبيق الهاتف والإدارة على أصل HTTPS واحد، لذا لا يلزم CORS أو WebSocket.

1. أنشئ مستودع Git خاصًا عند الحاجة. ادفع المشروع بعد مراجعة `.gitignore`. لا ترفع قاعدة الاختبار أو ملفات `.env` أو الشهادات أو الأسرار؛ ملفات `evidence` اختيارية للنشر.
2. أنشئ PostgreSQL مجانيًا في Render لنفس المنطقة (مؤقت: 30 يومًا)، أو استخدم PostgreSQL المجاني الخارجي لدى Neon مع `sslmode=require`/إعداد TLS الموصى به في لوحة المزود. استخدم عنوان الاتصال الداخلي لقاعدة Render عند توفره. لا تستخدم SQLite على Render؛ التطبيق يرفض إقلاع وضع السحابة دون PostgreSQL.
3. استخدم Blueprint من `render.yaml` أو أنشئ Python Web Service بخطة Free، Build: `pip install -r requirements.txt`، Start: `python run.py --host 0.0.0.0`، Health: `/api/health`. اضبط `SV_CLOUD=1`، `SV_ADMIN_PASSWORD` من 14–256 حرفًا و`DATABASE_URL` في لوحة المتغيرات السرية. لا تنسخ الأسرار في ملف المشروع أو الأمر المنشور. يلتقط المشغّل `PORT` من Render. اضبط Python على 3.12 باستخدام `PYTHON_VERSION` إذا اقتضت بيئة البناء.
4. راجع سجل الإقلاع، وافتح HTTPS ثم `/api/health` وتأكد من `ready`. جرّب تسجيل جهاز والإرسال، ثم أعد نشر الخدمة وتحقق من بقاء القراءات. انتظر بدء التشغيل البارد قبل العرض. قبل انتهاء قاعدة Render المؤقتة اختبر نسخة احتياطية واستعادة بواسطة `pg_dump`/`pg_restore` وأمّن مكان تخزينها.
5. لا تضف وسيلة دفع أو ترقية إن أردت إبقاء التكاليف صفرًا، وراجع الحصص وشروط الحساب. قد ينام خادم Render بعد 15 دقيقة خمولًا؛ الملفات المحلية غير دائمة وقد تُعلّق الخدمة عند استهلاك الحصص. Neon أيضًا محدود الحصص. الخيار المحلي على الكمبيوتر هو خطة العودة عند تعطل مزود سحابي.

المصادر: https://render.com/docs/free · https://render.com/docs/web-services · https://render.com/docs/websocket · https://neon.com/docs/introduction/plans · https://neon.com/docs/connect/connect-securely
