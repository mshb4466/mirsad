"""سجل الاتجاه اليومي وحصاد الليل."""
import os
import tempfile
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import daylog as L

NY = ZoneInfo("America/New_York")
T = lambda d, h, m=0: datetime(2026, 12, d, h, m, tzinfo=NY).astimezone(timezone.utc)
V = lambda k: {"available": True, "bias": {"key": k}, "confidence": "متوسطة"}


def day(d, o, cl, end=16):
    n = (end * 60 - 570) // 5
    return [{"t": T(d, 9, 30) + timedelta(minutes=5 * i), "o": o + (cl - o) * i / n, "h": max(o, cl) + 2, "l": min(o, cl) - 2, "c": o + (cl - o) * (i + 1) / n, "v": 1} for i in range(n)]


p = os.path.join(tempfile.mkdtemp(), "d.csv")
s = {}
L.note(s, T(29, 5), V("support")); assert not s.get("daylog")                       # مبكر جداً
L.note(s, T(29, 9, 0), V("support")); L.note(s, T(29, 9, 15), V("pressure"))
L.note(s, T(29, 9, 31), V("support"))                                                # بعد الافتتاح لا يُعدَّل
assert s["daylog"]["2026-12-29"]["said"] == "pressure"
assert L.settle(s, T(29, 15), day(29, 7400, 7350), p) == []                           # السوق مفتوح
assert L.settle(s, T(29, 16, 15), day(29, 7400, 7350)[:-10], p) == [] and s["daylog"]    # بيانات ناقصة: ينتظر
m = L.settle(s, T(29, 16, 15), day(29, 7400, 7350), p)
assert len(m) == 1 and "نعم، أفادك" in m[0] and "هبط 0.68%" in m[0] and "1 صح من 1" in m[0] and "الثلاثاء 29/12" in m[0] and "السجل قصير" in m[0]
assert L.settle(s, T(29, 16, 30), day(29, 7400, 7350), p) == [] and len(L.rows(p)) == 1    # مرة واحدة
L.note(s, T(30, 9), V("support")); m = L.settle(s, T(30, 16, 20), day(30, 7400, 7350), p)
assert "عكس السوق" in m[0] and "1 صح من 2" in m[0]
L.note(s, T(31, 9), V("neutral")); m = L.settle(s, T(31, 16, 20), day(31, 7400, 7410), p)
assert "لا يُحسب صحاً ولا غلطاً" in m[0] and "«مختلط» (بلا حكم): 1، تحرّك السوق بوضوح في 0 منها" in m[0] and "1 صح من 2" in m[0]
assert [L.judge(*x) for x in (("support", .1), ("neutral", .9), ("neutral", -.9), ("pressure", -.5), ("pressure", .5))] == ["flat", "none", "none", "ok", "wrong"]
s2 = {}; L.note(s2, T(25, 9), V("support")); assert not s2.get("daylog")               # عطلة
L.note(s2, T(26, 9), V("support")); assert not s2.get("daylog")                         # سبت
L.note(s2, T(24, 9), V("support")); assert len(L.settle(s2, T(24, 13, 15), day(24, 7400, 7450, 13), p)) == 1    # إغلاق مبكر
L.note(s2, T(28, 9), {"available": False}); assert not s2["daylog"]
B = {"components": [{"name": "الدولار", "tone": "support", "contribution": .05}, {"name": "الائتمان", "tone": "pressure", "contribution": -.12}]}
s3 = {}; L.note(s3, T(22, 9), V("neutral"), B); m3 = L.settle(s3, T(22, 16, 20), day(22, 7400, 7350), p)
assert "العامل رقم 1: الائتمان ▼ ضاغط للهبوط — ✅ مع السوق" in m3[0] and "1 صح من 1 (أيام الهبوط منها 1)" in m3[0]
L.note(s3, T(23, 9), V("neutral"), B); m3 = L.settle(s3, T(23, 16, 20), day(23, 7400, 7410), p)
assert "➖ لا حكم" in m3[0] and L.rows(p)[-1]["top_result"] == "flat" and L.rows(p)[0]["top_result"] == ""
print("نجح سجل الاتجاه")
print(m[0])
