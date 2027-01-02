#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
مِرصاد — مفاهيم من الجزء الرابع للعرض فقط، لا تدخل أي درجة أو اتجاه:
عمر الرأي (91) والسيناريو البديل (67.3)، المعنويات العامة بخمس درجات مقارنةً بالماكرو (67.2)، مقارنة بيان الفدرالي بسابقه (52)، وأفق ثمانية أسابيع (4.4).
"""
import difflib
import html
import math
import re
import statistics
import urllib.request
from datetime import date, datetime, timedelta

UA = {"User-Agent": "Mirsad/1.0 (+https://github.com/mshb4466/mirsad)"}
FED = "https://www.federalreserve.gov"
DAYS = ("الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد")


def _get(url, timeout=30):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


# ───────── الرأي: عمره وبديله ─────────

def life(state, bias, now):
    """مقارنة بآخر يوم تداول سابق: أقوى / أضعف / ثابت / انتهى."""
    if not (bias or {}).get("available") or bias.get("score") is None:
        return None
    box, d = state.setdefault("es_bias_days", []), now.date().isoformat()
    prev = [x for x in box if x["d"] < d]
    if now.weekday() < 5 or not box:
        box[:] = (prev + [{"d": d, "k": bias["key"], "s": bias["score"]}])[-15:]
    if not prev:
        return None
    p, n = prev[-1], 1
    for x in reversed(prev[:-1]):
        if x["k"] != p["k"]:
            break
        n += 1
    if p["k"] != bias["key"]:
        return {"key": "over", "text": "الرأي السابق انتهى" if p["k"] != "neutral" else "تكوّن ميل جديد", "days": 0}
    x = abs(bias["score"]) - abs(p["s"])
    k = "same" if bias["key"] == "neutral" else "up" if x >= .1 else "down" if x <= -.1 else "same"      # المختلط لا يقوى ولا يضعف
    return {"key": k, "text": {"up": "الرأي أقوى من أمس", "down": "الرأي أضعف من أمس", "same": "الرأي ثابت"}[k], "days": n + 1}


def alternative(bias):
    """السيناريو البديل بجملة واحدة من العوامل نفسها. وصف للبيئة، لا أمر تنفيذ."""
    cs = [x for x in (bias or {}).get("components") or [] if x.get("name") and x.get("tone") in ("support", "pressure")]
    cs.sort(key=lambda x: -abs(x.get("contribution") or 0))
    short = lambda x: re.sub(r"\s*\(.*?\)", "", x["name"])
    k = (bias or {}).get("key")
    if k not in ("support", "pressure"):
        u, dn = [x for x in cs if x["tone"] == "support"][:1], [x for x in cs if x["tone"] == "pressure"][:1]
        return f"يميل صعوداً إذا غلب {short(u[0])}، وهبوطاً إذا غلب {short(dn[0])}" if u and dn else None
    pro, con = [x for x in cs if x["tone"] == k], [x for x in cs if x["tone"] != k]
    if not pro:
        return None
    return f"ينقلب {'هبوطاً' if k == 'support' else 'صعوداً'} إذا تراجع أثر {short(pro[0])}" + (f" وقاد {short(con[0])}" if con else "")


def view(state, now, report, tr, fomc, closed):
    b = report.get("bias")
    v = {"life": life(state, b, now), "alternative": alternative(b), "sentiment": report.get("sentiment"), "fed": fed(state, now, tr), "horizon": horizon(state, now, fomc, closed)}
    return {k: x for k, x in v.items() if x}


# ───────── المعنويات العامة ─────────

LEVELS = (("قوية الإيجابية", .5), ("إيجابية", .15), ("محايدة", -.15), ("سلبية", -.5), ("قوية السلبية", -9))


def _z(p, k, n=5):
    c = [v for _, v in ((p.get(k) or {}).get("closes") or [])][-26:]
    if len(c) < 22 or min(c) <= 0:
        return None
    sd = statistics.pstdev([c[i] / c[i - 1] - 1 for i in range(1, len(c))]) * math.sqrt(n)
    return None if not sd else (c[-1] / c[-1 - n] - 1) / sd


def sentiment(p, bias_key=None, geo=None):
    """متوسط بسيط لأدلة السوق خلال 5 أيام، كل دليل مقيس بتذبذبه المعتاد. الحدود تقديرية غير معايَرة."""
    z = {k: _z(p, k) for k in ("es", "nq", "rsp", "spy", "hyg", "ief", "xlf", "vix", "dxy")}
    clip = lambda v: max(-1.0, min(1.0, v))
    dif = lambda a, b: None if z[a] is None or z[b] is None else clip(z[a] - z[b])
    vx, v3 = (p.get("vix") or {}).get("last"), (p.get("vix3m") or {}).get("last")
    y = (p.get("y10") or {}).get("closes") or []
    ev = [("حركة ES", None if z["es"] is None else clip(z["es"]), "صاعدة", "هابطة"), ("ناسداك مقابل ES", dif("nq", "es"), "أقوى", "أضعف"),
          ("مستوى VIX", None if not vx else clip((18 - vx) / 6), "هادئ", "مرتفع"), ("حركة VIX", None if z["vix"] is None else clip(-z["vix"]), "تهدأ", "ترتفع"),
          ("هيكل VIX", None if not vx or not v3 else clip((.95 - vx / v3) / .08), "مطمئن", "متوتر"), ("الائتمان", dif("hyg", "ief"), "مرتاح", "ضاغط"),
          ("اتساع السوق", dif("rsp", "spy"), "واسع", "ضيق"), ("البنوك والمال", dif("xlf", "spy"), "أقوى من السوق", "أضعف من السوق"),
          ("الدولار", None if z["dxy"] is None else clip(-z["dxy"]), "يخفف", "يضغط"), ("عائد 10 سنوات", clip(-(y[-1][1] - y[-6][1]) * 100 / 15) if len(y) > 5 else None, "يخفف", "يضغط")]
    if geo is not None:
        ev.append(("الجيوسياسة", clip(.2 - geo / 5), "هادئة", "متوترة"))
    got = [(n, v, a if v > 0 else b) for n, v, a, b in ev if v is not None]
    if len(got) < 7:
        return None
    s = sum(v for _, v, _ in got) / len(got)
    i = next(j for j, (_, t) in enumerate(LEVELS) if s >= t) if s > -.5 else 4
    side = 1 if i < 2 else -1 if i > 2 else 0
    mac = {"support": 1, "pressure": -1}.get(bias_key, 0)
    agree = "تتفق مع الماكرو" if side == mac else "تعارض الماكرو: خلاف يُذكر ولا يُخفى" if side * mac < 0 else "السوق محايد والماكرو له ميل" if not side else "السوق له ميل والماكرو مختلط"
    got.sort(key=lambda x: -abs(x[1]))
    return {"level": i, "label": LEVELS[i][0], "score": round(s, 2), "agree": agree, "clash": side * mac < 0,
            "why": [{"n": n, "v": w, "t": 1 if v > .15 else -1 if v < -.15 else 0} for n, v, w in got[:4]]}


# ───────── بيان الفدرالي ─────────

def statement(raw):
    """(التصويت، الجمل) من صفحة البيان الرسمية."""
    b = raw[max(raw.find('id="article"'), 0):]
    ps = [" ".join(html.unescape(re.sub("<[^>]+>", " ", p)).split()) for p in re.findall(r"<p[^>]*>(.*?)</p>", b, re.S)]
    vote = next((m.group(1).replace(" ", "").replace("–", "-") for p in ps for m in [re.search(r"by an? (\d+\s*[-–]\s*\d+) vote", p)] if m), None)
    body = [p for p in ps if len(p) > 60 and not re.search(r"^For (release|media)|approved the following|Washington, DC|Voting (for|against)|Share", p)]
    dis = next((p for p in ps if p.startswith("Voting against")), "")
    out = []
    for p in body:
        out += [x.strip() for x in re.split(r"(?<=[a-z0-9]\.)\s+(?=[A-Z])", p) if x.strip()]
    if len(out) < 4:
        raise ValueError("بيان غير مقروء")
    return vote, out, dis


def rng(sents):
    t = " ".join(sents)
    m = re.search(r"(raise|lower|maintain)[^.]*?federal funds rate[^.]*?(?:to|at) (\d[\d/-]*(?:\s*(?:to|-)\s*\d[\d/-]*)) percent", t)
    return (m.group(1), m.group(2)) if m else None


def compare(a, b):
    """ما حُذف وما أُضيف على مستوى الجملة. الجملة المعدّلة قليلاً تظهر في الجهتين."""
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    rem, add = [], []
    for op, i, j, k, l in sm.get_opcodes():
        if op != "equal":
            rem += a[i:j]
            add += b[k:l]
    return rem, add


ACT = {"raise": "رفع الفائدة", "lower": "خفض الفائدة", "maintain": "تثبيت الفائدة"}


def fed(state, now, tr, get=_get):
    """يُفحص مرة كل 6 ساعات؛ لا يُبنى إلا عند صدور بيان جديد. tr: [جمل] -> {جملة: ترجمة}. بلا ترجمة كاملة لا يُحفظ، فيُعاد في الفحص التالي."""
    c = state.get("fed_st") or {}
    if c.get("at") and now - datetime.fromisoformat(c["at"]) < timedelta(hours=6):
        return c.get("v")
    try:
        ds = sorted({d for d in re.findall(r"/newsevents/pressreleases/monetary(\d{8})a\.htm", get(FED + "/monetarypolicy/fomccalendars.htm")) if d <= now.strftime("%Y%m%d")})[-2:]
        if c.get("v") and c["v"]["d"] == ds[-1]:
            state["fed_st"] = {**c, "at": now.isoformat()}
            return c["v"]
        (v0, s0, d0), (v1, s1, d1) = (statement(get(f"{FED}/newsevents/pressreleases/monetary{d}a.htm")) for d in ds)
        rem, add = compare(s0, s1)
        day = lambda d: f"{int(d[6:])}/{int(d[4:6])}/{d[:4]}"
        act = [ACT.get((rng(s) or ("",))[0], "") for s in (s0, s1)]
        m = tr(rem + add)
        if any(x not in m for x in rem + add):
            raise ValueError("الترجمة لم تكتمل")
        ar = [m[x] for x in rem + add]
        v = {"d": ds[-1], "now": day(ds[1]), "prev": day(ds[0]), "act": act[1], "act0": act[0], "vote": v1, "vote0": v0,
             "rem": ar[:len(rem)], "add": ar[len(rem):], "same": len(s1) - len(add)}
    except Exception as e:  # noqa: BLE001
        print("بيان الفدرالي:", type(e).__name__, str(e)[:100])
        return c.get("v")
    state["fed_st"] = {"at": now.isoformat(), "v": v}
    return v


# ───────── أفق ثمانية أسابيع ─────────

def _d(y, t):
    return [f"{y}-{x}" for x in t.split()]


# مكتب الإحصاء (BLS) يرفض الطلبات الآلية، فمواعيده منقولة من جدوله الرسمي bls.gov/schedule/2027 (قُرئ 2/1/2027)؛ يُضاف جدول 2028 في نهاية السنة
BLS = {"الوظائف": _d(2027, "01-08 02-05 03-05 04-02 05-07 06-04 07-02 08-06 09-03 10-08 11-05 12-03"),
       "التضخم (CPI)": _d(2027, "01-13 02-11 03-10 04-13 05-12 06-10 07-14 08-11 09-14 10-14 11-10 12-10"),
       "أسعار المنتجين (PPI)": _d(2027, "01-14 02-12 03-12 04-14 05-13 06-11 07-15 08-10 09-10 10-15 11-12 12-15"),
       "فرص العمل (JOLTS)": _d(2027, "01-05 02-02 03-09 03-30 05-04 06-02 06-29 08-03 08-31 10-05 11-02 12-01")}
MON = "January February March April May June July August September October November December".split()


def _text(raw):
    return " ".join(html.unescape(re.sub("<[^>]+>", " ", raw)).split())


def bea(raw, a):
    """الناتج المحلي وتضخم PCE من جدول مكتب التحليل الاقتصادي. الصفحة بلا سنة: التاريخ الأقرب القادم."""
    out = []
    for m, d, n in re.findall(rf"({'|'.join(MON)}) (\d{{1,2}}) \d{{1,2}}:\d\d [AP]M (?:N ?ews|D ?ata|V ?isual)?\s*(GDP \(|Personal Income and Outlays)", _text(raw)):
        x = date(a.year, MON.index(m) + 1, int(d))
        x = x if x >= a else date(a.year + 1, x.month, x.day)
        out.append([x.isoformat(), "الناتج المحلي (GDP)" if n.startswith("GDP") else "التضخم المفضل للفدرالي (PCE)", 0])
    return out


def census(raw):
    return [[date(int(y), MON.index(m) + 1, int(d)).isoformat(), "مبيعات التجزئة", 0]
            for m, d, y in re.findall(rf"Advance Monthly Sales for Retail and Food Services ({'|'.join(MON)}) (\d{{1,2}}), (\d{{4}})", _text(raw))]


def horizon(state, now, fomc, closed, get=_get, weeks=8):
    """المواعيد من الجداول الرسمية للجهات الناشرة. يُجدَّد يومياً؛ موعد لم يُنشر لا يُقدَّر، وعند الفشل تبقى آخر نسخة أسبوعاً."""
    c = state.get("horizon") or {}
    a, z = now.date(), now.date() + timedelta(weeks=weeks)
    if not c.get("at") or now - datetime.fromisoformat(c["at"]) > timedelta(hours=20):
        rows = []
        for u, f in (("https://www.bea.gov/news/schedule", lambda t: bea(t, a)), ("https://www.census.gov/economic-indicators/calendar-listview.html", census)):
            try:
                rows += f(get(u))
            except Exception as e:  # noqa: BLE001
                print("أفق الأسابيع:", u.split("/")[2], type(e).__name__)
        if len({n for _, n, _ in rows}) == 3 or not c.get("at") or now - datetime.fromisoformat(c["at"]) > timedelta(days=7):
            c = state["horizon"] = {"at": now.isoformat(), "rows": rows}
    rows = [x for x in c.get("rows") or []] + [[d, n, 0] for n, ds in BLS.items() for d in ds]
    import deep
    rows += deep.drains(a, z)
    rows += [[d, "قرار الفدرالي", 1] for d in fomc] + [[d, "عطلة السوق الأمريكي", 2] for d in closed]
    out = {}
    for d, n, k in sorted(rows):
        x = date.fromisoformat(d)
        if a <= x <= z:
            m = x - timedelta(days=x.weekday())
            w = out.setdefault(m.isoformat(), {"w": f"{m.day}/{m.month}", "rows": []})
            e = {"d": f"{DAYS[x.weekday()]} {x.day}/{x.month}", "n": n, "k": k}
            if e not in w["rows"]:
                w["rows"].append(e)
    return list(out.values())
