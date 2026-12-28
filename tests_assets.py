# -*- coding: utf-8 -*-
"""اختبارات assets.py دون شبكة."""
import json
import os
import tempfile
from datetime import datetime, timedelta, timezone

import assets as A

NOW = datetime(2026, 12, 28, 14, 0, tzinfo=timezone.utc)
OK = 0


def t(name, cond):
    global OK
    assert cond, name
    OK += 1


def bars(last, chg, n=200, end=NOW):
    """n يوماً ينتهي بـ last، بتغيّر chg% خلال آخر 20 يوماً."""
    out, d, days = [], end.date(), []
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d.isoformat())
        d -= timedelta(days=1)
    days.reverse()
    s = last / (1 + chg / 100)
    for i, dd in enumerate(days):
        k = max(0, i - (n - 21)) / 20
        v = s + (last - s) * k
        v *= 1 + (0.002 if i % 2 else -0.002) * (i < n - 21)
        out.append((dd, v, v * 1.003, v * 0.997, v))
    return out


def ser(v0, v1, n=60, end=NOW):
    b = bars(1, 0, n, end)
    return [(b[i][0], v0 + (v1 - v0) * max(0, i - (n - 21)) / 20) for i in range(n)]


def px(dxy=0, y=0.0, es=0, vix=18, **k):
    p = {q: bars(100, 0) for q in A.SYMBOLS}
    p.update(dxy=bars(100, dxy), es=bars(7000, es), nq=bars(25000, es), vix=bars(vix, 0), cl_near=bars(60, 0), cl_far=bars(60, 0))
    p["y10"] = bars(4 + y, y / 4 * 100)
    p.update(k)
    return p


def sig(p, mac=None, rates=None, view=None, ms=None, funding=None):
    return A.raw_signals(p, {}, mac or {}, rates or {}, funding, view, ms or {}, NOW)


# الأوزان والتعريفات
for k, a in A.ASSETS.items():
    t("مجموع أوزان " + k, abs(sum(w for w, _ in a["w"].values()) - 1) < 1e-9)
    t("أسماء عوامل " + k, all(f in A.FACTORS for f in a["w"]))
    t("سعر وأخبار " + k, k in A.SYMBOLS and k in A.NEWS)

# الاتجاه: كل أصل يقرأ العامل نفسه بطريقته
be = {"bei10": ser(2.3, 2.3)}
s = sig(px(dxy=4, y=0.4), be)
g = {c["key"]: c["signal"] for c in A.bias_for("gold", s)["components"]}
t("الدولار الصاعد يضغط على الذهب", g["dxy"] < -.9)
t("العائد الحقيقي الصاعد يضغط على الذهب", g["real"] < -.9)
t("بلا بيانات كافية: غير متاح لا رقم", A.bias_for("gold", {})["key"] == "na")
s = sig(px(es=8, vix=12))
f = lambda k: {c["key"]: c["signal"] for c in A.bias_for(k, s)["components"]}
t("شهية المخاطرة تدعم يورو/ين", f("eurjpy")["es"] > .9)
t("وتضغط على يورو/نيوزيلندي", f("eurnzd")["es"] < -.9)
t("عائد نيوزيلندا يُذكر ناقصاً", "فرق العائد: اليورو − نيوزيلندا" in A.bias_for("eurnzd", s)["missing"])
r = {"ez2": ser(2.0, 2.4)}
t("اتساع فرق العائد يدعم اليورو", sig(px(), {"y2": ser(3.5, 3.5)}, r)["d_us"][0] > .5)
t("سلسلة قديمة تُرفض", "d_us" not in sig(px(), {"y2": ser(3.5, 3.5, end=NOW - timedelta(days=40))}, r))
t("عقود نفط قريبة أغلى = شح", sig(px(cl_near=bars(63, 0)))["curve"][0] > .9)

# الجيوسياسة: النفط لا يتأثر بقصة لا تخص الطاقة أو مناطقها
v = {"geo": [{"title": "Missile attack near North Korea", "severity": 4, "regions": ["كوريا"], "deesc": False}], "geo_confirmed": True}
t("الذهب يتأثر", A.geo_level(v) == 1.0)
t("النفط لا يتأثر", A.geo_level(v, True) == 0.0)

# المخزون: الموثّق فقط
act = lambda st: {"actuals": {"US|oil:crude-oil-inventories|x": {"status": st, "time": (NOW - timedelta(days=2)).isoformat(), "actual": "-2.8M", "forecast": "-0.9M"}}}
t("سحب أكبر من المتوقع", abs(A.stocks_surprise(act("verified_official"), NOW) + 1.9) < 1e-9)
t("رقم من عنوان خبر لا يُستعمل", A.stocks_surprise(act("needs_check"), NOW) is None)
t("تفاعل الأصول مع تضخم أعلى", [A.reaction(k, "infl", "0.4%", "0.2%") for k in ("gold", "eurusd", "oil")] == ["bear", "bear", "mixed"])
t("بطالة أعلى تدعم الذهب", A.reaction("gold", "unemp", "4.5%", "4.2%") == "bull")
t("مخزون أعلى يضغط على النفط", A.reaction("oil", "oil", "3.0M", "1.0M") == "bear")

# الأحداث بحسب عملة الأصل
raw = [{"date": "2026-12-28T10:00:00-05:00", "country": c_, "title": ti, "impact": im, "forecast": "", "previous": ""} for c_, ti, im in
       (("USD", "CB Consumer Confidence", "High"), ("JPY", "BOJ Policy Rate", "High"), ("EUR", "German Prelim CPI m/m", "High"), ("USD", "Crude Oil Inventories", "Low"))]
cal = A.parse_calendar(raw)
nm = lambda k: [e["title"] for e in A.events_for(k, cal, {}, NOW)[1]]
t("أحداث يورو/ين", nm("eurjpy") == ["BOJ Policy Rate", "German Prelim CPI m/m"])
t("أحداث النفط", nm("oil") == ["CB Consumer Confidence", "Crude Oil Inventories"])

# المحللات
t("ECB", A.parse_ecb("KEY,TIME_PERIOD,OBS_VALUE\nx,2026-12-23,2.1\nx,2026-12-24,2.2\n")[-1] == ("2026-12-24", 2.2))
t("MOF", A.parse_mof("Interest Rate,,\nDate,1Y,10Y\n2026/12/24,1.0,2.05\n,,\n") == [("2026-12-24", 2.05)])
t("BoE", A.parse_boe("DATE,IUDSNPY\n24 Dec 2026,3.9\n") == [("2026-12-24", 3.9)])
row = ["EURO FX - CHICAGO MERCANTILE EXCHANGE", "261221", "2026-12-21", "099741", "", "", "", "1000"] + ["0"] * 25
row[14], row[15], row[11], row[12] = "300", "100", "500", "100"
c1 = A.parse_cot(",".join(row), "fin", "099741", "EURO FX")
t("COT", (c1["fast"], c1["slow"]) == (20.0, 40.0))
try:
    A.parse_cot(",".join(row), "fin", "099741", "YEN")
    t("اسم مخالف يُرفض", False)
except ValueError:
    t("اسم مخالف يُرفض", True)

# ديريبت والجاما
res = [{"instrument_name": f"BTC-29JAN27-{k}-{cp}", "mark_iv": 50, "underlying_price": 90000, "open_interest": 100 if (cp == "C") == (k > 90000) else 10}
       for k in range(60000, 121000, 1000) for cp in "CP"]
spot, cs = A.deribit_contracts(res, NOW)
gv = A.gamma_view(spot, cs, NOW, NOW, 1.0, "x", .15)
t("جدران البيتكوين", gv["ok"] and gv["put_wall"] <= 90000 <= gv["call_wall"])
# سلال الاستحقاق: مجموعها = الكل، والمنتهي لا يُحسب، والسلة القليلة تُطفأ
def leg(exp, k, kind, oi=50):
    t_ = A.gm._expiry_t(exp, NOW)
    sv = .2 * t_ ** .5
    d1 = (A.math.log(600 / k) + sv * sv / 2) / sv
    return {"exp": exp, "kind": kind, "k": float(k), "iv": .2, "oi": oi, "gamma": A.math.exp(-d1 * d1 / 2) / (2.5066 * 600 * sv)}
mix = [leg(e, k, cp, 90 if (cp == "C") == (k > 600) else 20) for e in ("261228", "261230", "270115") for k in range(580, 621) for cp in "CP"] + [leg("261224", 600, "C", 10 ** 7)]
xv = A.gamma_view(600.0, mix, NOW, NOW, 1.0, "x", .05)
xe = xv["exp"]
t("السلال المتاحة", [b for b, i in xe["buckets"].items() if i["ok"]] == ["0", "wk", "later"] and xe["first"] == "اليوم" and xe["buckets"]["0"]["from"] == "28/12")
t("مجموع السلال = الكل", all(abs(sum(xe["net"][b][i] or 0 for b in xe["net"]) - r["net"]) <= 3 for i, r in enumerate(xv["strikes"])))
t("كل تركيبة لها مستويات", set(xe["sets"]) == {"0", "wk", "later", "0+wk", "0+later", "wk+later"} and all(v["call_wall"] >= 600 >= v["put_wall"] for v in xe["sets"].values()))
t("صافي التركيبة = مجموع سلالها", abs(xe["sets"]["0+wk"]["net"] - xe["sets"]["0"]["net"] - xe["sets"]["wk"]["net"]) <= 3)
few = A.gamma_view(600.0, [c for c in mix if c["exp"] != "261228"] + [leg("261228", 600, "C")], NOW, NOW, 1.0, "x", .05)["exp"]
t("سلة قليلة العقود تُطفأ", not few["buckets"]["0"]["ok"] and "0" not in few["net"])
Z = lambda *a: datetime(2026, 12, *a, tzinfo=timezone.utc)
t("عطلة الأسبوع = الجلسة القادمة", A.exp_ref(Z(27, 0, 30))[1] == "الجلسة القادمة" and str(A.exp_ref(Z(27, 0, 30))[0]) == "2026-12-28")
t("بعد إغلاق الاثنين = غداً", str(A.exp_ref(Z(28, 22))[0]) == "2026-12-29" and A.exp_ref(Z(28, 22))[1] == "غداً")
t("البيتكوين ينتهي يومياً", str(A.exp_ref(Z(27, 7), True)[0]) == "2026-12-27" and str(A.exp_ref(Z(27, 9), True)[0]) == "2026-12-28")
t("التحويل بالنسبة", A.gamma_view(spot, cs, NOW, NOW, 2.0, "x", .15)["call_wall"] == gv["call_wall"] * 2)

# منهج الكتاب
t("عنوان جيوسياسي بلا تأكيد لا يُحسب", A.geo_level({**v, "geo_confirmed": False}) == 0.0)
s = sig(px(dxy=4, y=0.4), be)
wt = lambda b: {c_["key"]: c_["weight"] for c_ in b["components"]}
b0, b1 = A.bias_for("gold", s), A.bias_for("gold", s, None, "inflation")
t("المحرّك يغيّر الوزن", wt(b1)["real"] > wt(b0)["real"] and abs(sum(wt(b1).values()) - b1["coverage"]) < .01)
rel_ = {"actuals": {"x": {"impact": "High", "status": "verified_secondary", "time": (NOW - timedelta(hours=1)).isoformat(), "title": "Core CPI m/m"}}}
t("إصدار تضخم يقود الذهب", A.lead_for("gold", s, rel_, {}, NOW) == "inflation")
t("ولا يقود يورو/باوند", A.lead_for("eurgbp", s, rel_, {}, NOW) is None)
import random
random.seed(3)
hh, x, y = {"gold": {}, "dxy": {}}, 100.0, 100.0
for i in range(140):
    e_ = random.gauss(0, .001)
    x, y = x * (1 + e_), y * (1 - e_)
    k_ = (NOW - timedelta(hours=139 - i)).isoformat()
    hh["gold"][k_], hh["dxy"][k_] = x, y
t("علاقة قوية تُبقي الوزن", A.relation(hh, "gold", "dxy", -1)[0] == 1.0)
t("علاقة معاكسة تخفض الوزن", A.relation(hh, "gold", "dxy", 1)[0] == .5)
t("سبب النمو يخفف ضغط العائد على ناسداك", A.cause_mult("nq", "real", {"real": (.8, ""), "es": (.6, ""), "dxy": (0, "")})[0] == .5)
t("سبب النفط: طلب", A.driver_text("oil", {"copper": (.5, ""), "es": (.5, "")}) == "تحسن الطلب")
t("سيناريوهات كاملة", set(b0["scenarios"]) == {"base", "alternative", "confirm", "invalidate"} and "هبوطاً" in b0["scenarios"]["base"])
t0 = NOW - timedelta(hours=2)
up_ = {"gold": {(NOW - timedelta(hours=60 - i)).isoformat(): 100 + (.01 if i % 2 else 0) + (2 if i > 58 else 0) for i in range(61)}}
t("السوق يرفض القراءة", A.market_answer(up_, "infl", "bear", "gold", t0, NOW)[0] == "mixed")
t("السوق يؤيدها", A.market_answer(up_, "infl", "bull", "gold", t0, NOW)[0] == "bull")

hs = lambda rows: {"cot_hist": {"133741": [{"date": d_, "fast": f_, "slow": s_} for d_, f_, s_ in rows]}}
N2 = datetime(2027, 1, 20, tzinfo=timezone.utc)
full4 = [("2026-12-21", 0, 10), ("2027-01-11", 1, 11), ("2027-01-13", 9, 9), ("2027-01-18", 1.5, 11)]
t("COT: اتفاق السريع والبطيء", A.cot_for("btc", hs(full4), None, N2)["verdict"] == "up")
t("COT: المقارنة بيوم الأسبوع نفسه", A.cot_chg(hs(full4)["cot_hist"]["133741"], "fast", 1) == .5)
t("COT: خلاف = محايد", A.cot_for("btc", hs(full4[:3] + [("2027-01-18", 0, 11)]), None, N2)["verdict"] == "flat")
t("COT: تاريخ ناقص لا يُخترع", A.cot_for("btc", hs(full4[-1:]), None, N2)["verdict"] is None)
bb = {"key": "support", "confidence": "مرتفعة", "score": .5}
A.cot_filter(bb, {"verdict": "down"})
t("COT يخفض الثقة ولا يغير الاتجاه", bb["confidence"] == "متوسطة" and bb["key"] == "support")
st = {}
mk_ = lambda k, s_: {"available": True, "key": k, "score": s_}
A.carry("gold", mk_("support", .4), st, NOW)
t("القراءة بلا تغيير", A.carry("gold", mk_("support", .42), st, NOW + timedelta(days=1)) == "بلا تغيير")
t("القراءة السابقة لم تعد صالحة", A.carry("gold", mk_("pressure", -.4), st, NOW + timedelta(days=2)) == "القراءة السابقة لم تعد صالحة")
A.standing_lead("gold", "inflation", st, NOW)
t("المحرّك يستمر في اليوم الهادئ", A.standing_lead("gold", None, st, NOW + timedelta(days=2)) == ("inflation", True))
t("ثم ينتهي", A.standing_lead("gold", None, st, NOW + timedelta(days=9)) == (None, False))

# عوامل من البحث
up = A.momentum(bars(4300, 8))
t("زخم صاعد يدعم الذهب", up[0] > .3 and A.ASSETS["gold"]["w"]["mom"][1] == 1)
s = sig(px(oil=bars(80, 15), ttf=bars(40, 25)), {"y2": ser(3.5, 3.5)}, {"ez2": ser(2.0, 2.0), "ez10": ser(2.8, 2.8), "ez10all": ser(3.2, 3.5), "uk5": ser(3.9, 3.9), "uk20": ser(5.0, 5.3)})
c2 = lambda k: {x_["key"]: x_["signal"] for x_ in A.bias_for(k, s)["components"]}
t("الطاقة الغالية تضغط على اليورو", c2("eurusd")["energy"] < -.9)
t("علاوة ديون اليورو تضغط على اليورو", c2("eurjpy")["ez_risk"] < -.9)
t("علاوة السندات البريطانية ترفع يورو/باوند", c2("eurgbp")["gilt"] > .9)
g_ = A.parse_calendar([{"date": "2026-12-28T15:00:00+00:00", "country": "NZD", "title": "GDT Price Index", "impact": "Low"}])
t("مزاد الألبان في أحداث النيوزيلندي", [e["name"] for e in A.events_for("eurnzd", g_, {}, NOW)[1]] == ["مزاد الألبان GDT (نيوزيلندا)"])

# الأرباح
import earnings as E
cl_ = [("2026-12-21", 100.0), ("2026-12-22", 100.0), ("2026-12-23", 96.0), ("2026-12-24", 96.0)]
et_ = lambda d_, h_: datetime(2026, 12, d_, h_, 5, tzinfo=E.NY)
er_ = E.rows_for("META", [(et_(22, 16), 1.0, 1.05), (et_(30, 16), 1.2, float("nan"))], cl_, NOW)
t("الربح أعلى والسهم نزل = مختلط", er_[0]["effect"] == "mixed" and er_[0]["surprise"] == 5.0 and er_[0]["move"] == -4.0)
t("القادم بلا نتيجة مخترعة", er_[1]["act"] is None and er_[1]["effect"] is None)
t("قبل الافتتاح: جلسة اليوم نفسه", E.move_after(cl_, "2026-12-23", "before") == -4.0)
t("وقت غير محدد: لا رد فعل مخمَّن", E.move_after(cl_, "2026-12-22", None) is None)
t("توافق = داعم أو ضغط", (E.effect(10, 3)[0], E.effect(-10, -5)[0], E.effect(10, None)[0]) == ("bull", "bear", "wait"))
t("أرباح قريبة ترفع مخاطرة ناسداك", E.soon(er_, datetime(2026, 12, 29, tzinfo=timezone.utc)) == ["META"])
p3 = px()
r0, r1 = (A.build(NOW, p3, {}, {}, None, {}, None, None, None, {}, {}, None, x_)["assets"]["nq"] for x_ in (None, [dict(er_[1], at=(NOW + timedelta(hours=9)).isoformat())]))
t("المخاطرة ترتفع والاتجاه لا يتغير", r1["risk"]["score"] > r0["risk"]["score"] and r1["bias"].get("score") == r0["bias"].get("score"))

# بناء كامل، وفشل كل المصادر الاختيارية
st = {}
full = A.build(NOW, px(dxy=3, y=.3, es=4), st, {}, v, {}, None, cal, None, {"btc": gv}, {})
t("كل الأصول موجودة", list(full["assets"]) == list(A.ASSETS))
t("لا جاما للأزواج المتقاطعة", not full["assets"]["eurjpy"]["gamma"]["ok"])
t("JSON صالح", "NaN" not in json.dumps(full, ensure_ascii=False, default=str))
p2 = px()
del p2["gold"]
t("سعر مفقود = خطأ صريح للأصل وحده", "error" in A.build(NOW, p2, {}, {}, None, None, None, None, None, {}, {})["assets"]["gold"])

# الذاكرة: فشل المصدر يبقي آخر قيمة، ثم تنتهي
st = {}
A.cached(st, "x", 10, NOW, lambda: 5)
boom = lambda: 1 / 0
t("آخر قيمة عند الفشل", A.cached(st, "x", 10, NOW + timedelta(hours=1), boom) == 5 and not st["sources"]["x"]["ok"])
t("القيمة القديمة تنتهي", A.cached(st, "x", 10, NOW + timedelta(days=9), boom) is None)

# جاما قديمة لا تُعرض كأنها حالية
gx = {"ok": True, "at": (NOW - timedelta(days=4)).isoformat()}
# سجل يوم الجاما: الأساس أول لقطة، وتغيّر نسبة التحويل ليس تغيّراً في المستوى
_mk = lambda at, r, cw: {"ok": True, "at": at, "ratio": r, "spot": 100 * r, "call_wall": cw * r, "put_wall": 95 * r, "flip": None, "strikes": [{"k": 95 * r, "net": 1}], "exp": {"sets": {"0": {"call_wall": cw * r}}}}
_st = {}
_a = A.gamma_day(_st, "gold", _mk("2026-12-28T13:00:00+00:00", 10.0, 105))
t("جاما اليوم: لا أساس عند أول لقطة", _a["day"]["base"] is None and len(_a["day"]["pts"]) == 1)
_b = A.gamma_day(_st, "gold", _mk("2026-12-28T15:00:00+00:00", 11.0, 105))["day"]
t("جاما اليوم: النسبة لا تُحسب تغيّراً", _b["base"]["call_wall"] == 1155.0 == _b["base"]["exp"]["sets"]["0"]["call_wall"] and _b["pts"][0]["call_wall"] == 1155.0 and _b["base"]["strikes"][0]["k"] == 1045.0)
A.gamma_day(_st, "gold", _mk("2026-12-28T15:00:00+00:00", 11.0, 105))
t("جاما اليوم: اللقطة نفسها لا تتكرر", len(_st["gday"]["gold"]["pts"]) == 2)
t("جاما اليوم: يوم جديد يبدأ من جديد", A.gamma_day(_st, "gold", _mk("2026-12-29T13:00:00+00:00", 11.0, 107))["day"]["base"] is None)
t("جاما اليوم: بيتكوين بتقويم UTC", A.gamma_day({}, "btc", _mk("2026-12-29T01:00:00+00:00", 1.0, 1)) and (lambda s: (A.gamma_day(s, "btc", _mk("2026-12-29T01:00:00+00:00", 1.0, 1)), s["gday"]["btc"]["day"])[1])({}) == "2026-12-29")
t("جاما عطلة ممتدة تبقى", A.gamma_fresh(gx, NOW) is gx)
t("جاما عمرها شهر لا تُعرض", not A.gamma_fresh({"ok": True, "at": (NOW - timedelta(days=33)).isoformat()}, NOW)["ok"] and A.gamma_fresh(None, NOW) is None)

# السجل: مرة واحدة في اليوم
h = os.path.join(tempfile.mkdtemp(), "h.csv")
n1, n2 = A.log_history(full, NOW, h), A.log_history(full, NOW, h)
t("سجل يومي بلا تكرار", n1 > 0 and n2 == 0)
t("لا نسبة نجاح على عيّنة صغيرة", "أقل من 20" in A.report(h))
print(f"نجحت كل الاختبارات ({OK})")
