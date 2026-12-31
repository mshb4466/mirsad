#!/usr/bin/env python3
"""اختبارات بديل أسعار العقود الآجلة وقسم «اليوم وأمس»."""
from datetime import datetime, timedelta, timezone
import dashboard, futq
T = lambda *a: datetime(2026, 12, *a, tzinfo=timezone.utc)
n = 0
def ok(x, m):
    global n; assert x, m; n += 1; print("PASS", m)
B = lambda t, c: dict(dict.fromkeys("ohlc", c), t=t, v=5.0)
es = [B(T(31, 14, 55), 100.0), B(T(31, 15, 0), 102.0)]
spy = lambda s: [B(T(31, 14, 55), 10.0), B(T(31, 15, 0), 10.2), B(T(31, 15, 5), 10.3), B(T(31, 16, 5), 10.1)]
r = futq.extend(es, "ES=F", T(31, 16, 10), spy)
ok(r[:2] == es and len(r) == 4 and abs(r[2]["c"] - 103.0) < 1e-9 and r[3]["proxy"] == "SPY" and r[3]["v"] == 0, "الذيل يُكمل من SPY والفعلي لا يُمس")
ok(futq.extend(es, "ES=F", T(31, 15, 10), spy) == es, "أسعار حديثة: لا إكمال")
ok(futq.extend(es, "TTF=F", T(31, 16, 10), spy) == es, "لا صندوق مقابل: لا إكمال")
ok(futq.extend(es, "ES=F", T(31, 16, 10), lambda s: spy(s)[2:]) == es, "بلا شمعة مشتركة للوصل: لا إكمال")
def boom(s): raise OSError
ok(futq.extend(es, "ES=F", T(31, 16, 10), boom) == es, "فشل الجلب لا يكسر شيئاً")
now = T(31, 16, 10)
ok(dashboard._past_from(now) == T(29, 21), "أمس يبدأ منتصف ليل بغداد")
ok(dashboard._past_from(now) <= T(30, 15, 30), "نفط أمس يبقى بعد مرور 24 ساعة")
ok(dashboard._past_from(T(31, 21, 30)) == T(30, 21), "بعد منتصف ليل بغداد يتقدّم اليوم")
print("DONE", n)
