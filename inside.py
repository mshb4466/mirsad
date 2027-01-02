#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
مِرصاد — داخل الرقم: مكوّنات الأرقام الكبرى كما في الجزء الرابع من الكتاب (عرض وشرح فقط، لا تدخل أي درجة أو اتجاه).
كل الأرقام من FRED. أي مكوّن ناقص أو شهر غير متصل يُحذف سطره ولا يُقدَّر.
"""
from datetime import date, datetime, timedelta

SERIES = {
    "cpi": "CPIAUCSL", "core": "CPILFESL", "shelter": "CUSR0000SAH1", "serv": "CUSR0000SASLE", "goods": "CUSR0000SACL1E", "energy": "CPIENGSL", "food": "CPIUFDSL",
    "nfp": "PAYEMS", "priv": "USPRIV", "gov": "USGOVT", "part": "CIVPART", "hours": "AWHAETP", "un": "UNRATE",
    "g": "A191RL1Q225SBEA", "g_c": "DPCERY2Q224SBEA", "g_f": "A007RY2Q224SBEA", "g_i": "A014RY2Q224SBEA", "g_g": "A822RY2Q224SBEA", "g_x": "A019RY2Q224SBEA",
    "rs": "RSAFS", "rs_a": "RSMVPD", "rs_g": "RSGASS", "rs_b": "RSBMGESD", "rs_f": "RSFSDP",
    "y10": "DGS10", "real": "DFII10", "be": "T10YIE", "f5": "T5YIFR", "c3m": "T10Y3M", "ig": "BAMLC0A0CM", "hy": "BAMLH0A0HYM2",
    "res": "WRESBAL", "tga": "WTREGEN", "permit": "PERMIT", "start": "HOUST", "sales": "EXHOSLUSM495S", "trade": "BOPGSTB", "cap": "TCU",
}
MONTHS = ("كانون الثاني", "شباط", "آذار", "نيسان", "أيار", "حزيران", "تموز", "آب", "أيلول", "تشرين الأول", "تشرين الثاني", "كانون الأول")
TTL_H = 12


def _back(d, n):
    y, m = divmod(d.year * 12 + d.month - 1 - n, 12)
    return date(y, m + 1, 1)


def at(rows, n=0, ref=None):
    """قيمة الشهر الواقع قبل n شهراً من آخر شهر (أو ref)، بالتاريخ لا بالترتيب: شهر لم يُنشر لا يُستبدل بغيره."""
    if not rows:
        return None
    r = ref or date.fromisoformat(rows[-1][0])
    return dict(rows).get(_back(r, n).isoformat())


def mm(rows, n=0):
    a, b = at(rows, n), at(rows, n + 1)
    return (a / b - 1) * 100 if a and b else None


def yy(rows, n=0):
    a, b = at(rows, n), at(rows, n + 12)
    return (a / b - 1) * 100 if a and b else None


def chg(rows, k):
    return rows[-1][1] - rows[-1 - k][1] if rows and len(rows) > k else None


def mon(rows):
    return MONTHS[int(rows[-1][0][5:7]) - 1]


def day(rows):
    return f"{int(rows[-1][0][8:])}/{int(rows[-1][0][5:7])}"


def _p(v, n=1):
    return None if v is None else f"{v:+.{n}f}%".replace("+0.0%", "0.0%").replace("-0.0%", "0.0%")


def _row(name, val, tone=0):
    return None if val is None else {"n": name, "v": val, "t": tone}


def _sec(key, title, when, rows, read):
    rows = [r for r in rows if r]
    return {"key": key, "title": title, "when": when, "rows": rows, "read": read} if len(rows) >= 2 and read else None


def inflation(d):
    if not d.get("cpi") or not d.get("core"):
        return None
    x = {k: mm(d.get(k)) for k in ("core", "shelter", "serv", "goods", "energy", "food")}
    hot = [n for k, n in (("shelter", "السكن"), ("serv", "الخدمات")) if (x[k] or 0) >= .25]
    c, e, y = x["core"], x["energy"], yy(d["cpi"])
    if c is None:
        return None
    sticky = f"الضغط من {' و'.join(hot)}، وهو النوع البطيء الذي يقلق الفدرالي" if hot else "لا ضغط واضحاً من السكن والخدمات"
    sticky += "، والطاقة رفعت الرقم العام لكنها متقلبة" if (e or 0) > 1 else "، والطاقة خفّضت الرقم العام لكنها متقلبة" if (e or 0) < -1 else ""
    out = mm(d["cpi"], 11)
    base = "" if out is None else f". الشهر الذي يخرج من الحساب السنوي كان {_p(out)}: إن جاء القادم أعلى منه ارتفع السنوي، وإن جاء أقل نزل"
    f = lambda k: 1 if (x[k] or 0) >= .25 else -1 if (x[k] or 0) < 0 else 0
    return _sec("infl", "التضخم من الداخل (CPI)", mon(d["cpi"]),
                [_row("السنوي العام", _p(y))] + [_row(n, _p(x[k]), f(k)) for k, n in (("core", "الأساسي"), ("shelter", "السكن"), ("serv", "الخدمات بلا طاقة"), ("goods", "السلع الأساسية"), ("energy", "الطاقة"), ("food", "الغذاء"))],
                sticky + base + ".")


def jobs(d):
    k = lambda s, n=0: None if at(d.get(s), n) is None or at(d.get(s), n + 1) is None else at(d[s], n) - at(d[s], n + 1)
    tot, prv, gov, un, pt, h = (k(s) for s in ("nfp", "priv", "gov", "un", "part", "hours"))
    if tot is None or un is None or pt is None:
        return None
    un, pt = round(un, 1), round(pt, 1)
    if un < 0:
        r = "البطالة نزلت لأن ناساً خرجوا من سوق العمل، فالنزول ليس قوة" if pt < 0 else "البطالة نزلت والمشاركة لم تنزل: تحسّن حقيقي"
    elif un > 0:
        r = "البطالة ارتفعت لأن ناساً عادوا يبحثون عن عمل، فالارتفاع أخف مما يبدو" if pt > 0 else "البطالة ارتفعت بلا زيادة في المشاركة: ضعف حقيقي"
    else:
        r = "البطالة ثابتة" + ("، لكن المشاركة نزلت وهذا يخفي ضعفاً" if pt < 0 else "")
    if prv is not None and tot > 0 and prv < tot / 2:
        r += ". أكثر الوظائف من الحكومة لا من القطاع الخاص"
    if prv is not None and abs(prv) < 30:
        r += ". القطاع الخاص شبه متوقف عن التوظيف"
    th = lambda v: None if v is None else f"{v:+.0f} ألف"
    sg = lambda v: 0 if not v else 1 if v > 0 else -1
    return _sec("jobs", "الوظائف من الداخل", mon(d["nfp"]),
                [_row("الوظائف الجديدة", th(tot), sg(tot)), _row("القطاع الخاص", th(prv), sg(prv)), _row("الحكومة", th(gov), sg(gov)),
                 _row("البطالة", f"{at(d['un']):.1f}% ({un:+.1f})" if un else f"{at(d['un']):.1f}%", -sg(un)), _row("المشاركة", f"{at(d['part']):.1f}% ({pt:+.1f})" if pt else f"{at(d['part']):.1f}%", sg(pt)),
                 _row("ساعات العمل", None if h is None else f"{at(d['hours']):.1f}" + (f" ({h:+.1f})" if round(h, 1) else ""), sg(round(h or 0, 1)))], r + ".")


def gdp(d):
    ks = (("g_c", "المستهلك"), ("g_f", "استثمار الشركات والسكن"), ("g_i", "المخزون"), ("g_g", "الحكومة"), ("g_x", "صافي التصدير"))
    if any(not d.get(k) for k, _ in ks) or not d.get("g") or len({d[k][-1][0] for k, _ in ks} | {d["g"][-1][0]}) != 1:
        return None
    v = {k: d[k][-1][1] for k, _ in ks}
    g, core = d["g"][-1][1], v["g_c"] + v["g_f"]
    r = f"الطلب المحلي الخاص (المستهلك والاستثمار) أعطى {core:+.1f} من أصل {g:+.1f}"
    r += "، فالنمو له أساس" if core >= g * .6 and core > 1 else "، فالأساس أضعف من العنوان"
    if abs(v["g_i"]) >= 1:
        r += f". المخزون وحده {v['g_i']:+.1f}، وهذا يُعكس غالباً في الربع التالي"
    q = (int(d["g"][-1][0][5:7]) - 1) // 3
    return _sec("gdp", "النمو من الداخل (GDP)", "الربع " + ("الأول", "الثاني", "الثالث", "الرابع")[q],
                [_row("النمو السنوي", _p(g))] + [_row(n, f"{v[k]:+.1f}", 1 if v[k] >= .5 else -1 if v[k] <= -.5 else 0) for k, n in ks], r + ".")


def retail(d):
    ks = ("rs", "rs_a", "rs_g", "rs_b", "rs_f")
    if any(not d.get(k) for k in ks) or len({d[k][-1][0] for k in ks}) != 1:
        return None
    ctl = [(x, v - sum(dict(d[k]).get(x, float("nan")) for k in ks[1:])) for x, v in d["rs"]]
    t, c, c1 = mm(d["rs"]), mm(ctl), mm(ctl, 1)
    if t is None or c is None or c != c:
        return None
    r = "المستهلك الفعلي أقوى من العنوان" if c - t >= .15 else "المستهلك الفعلي أضعف من العنوان" if t - c >= .15 else "العنوان والمستهلك الفعلي متقاربان"
    return _sec("retail", "التجزئة من الداخل", mon(d["rs"]), [_row("الرقم العام", _p(t)), _row("المجموعة الضابطة", _p(c), 1 if c >= .2 else -1 if c < 0 else 0), _row("الضابطة قبل شهر", _p(c1)),
                                                     _row("السيارات", _p(mm(d["rs_a"]))), _row("الوقود", _p(mm(d["rs_g"])))], r + ". الضابطة محسوبة بطرح السيارات والوقود ومواد البناء والمطاعم، وهي أقرب رقم للناتج المحلي.")


def _joint(d, *ks):
    """آخر يوم تشترك فيه السلاسل والتغيّر خلال 5 أيام عمل مشتركة."""
    ms = [dict(d.get(k) or []) for k in ks]
    c = sorted(set.intersection(*(set(m) for m in ms))) if all(ms) else []
    return (c[-1], [(m[c[-1]], round((m[c[-1]] - m[c[-6]]) * 100)) for m in ms]) if len(c) > 5 else None


def yields(d):
    j = _joint(d, "y10", "real", "be")
    if not j:
        return None
    (y, dy), (r, dr), (b, db) = j[1]
    w = "أكثره من العائد الحقيقي" if abs(dr) >= 2 * abs(db) else "أكثره من توقعات التضخم" if abs(db) >= 2 * abs(dr) else "من الاثنين معاً"
    if abs(dy) < 5:
        t = "العائد لم يتحرك بوضوح هذا الأسبوع"
    elif dy > 0:
        t = f"العائد صعد، {w}" + ("، وهذا يضغط على تقييم الأسهم والذهب" if dr > abs(db) else "")
    else:
        t = f"العائد نزل، {w}" + ("، وهذا يخفف الضغط عن الأسهم" if -dr > abs(db) else "")
    bp = lambda v, c: f"{v:.2f}% ({c:+d})"
    c3 = d.get("c3m")
    if c3 and c3[-1][1] < 0:
        t += ". المنحنى مقلوب: سؤال عن الركود، لا إشارة توقيت"
    return _sec("yields", "عائد 10 سنوات من الداخل", f"{int(j[0][8:])}/{int(j[0][5:7])}، التغيّر خلال 5 أيام بالنقاط",
                [_row("العائد", bp(y, dy)), _row("الحقيقي", bp(r, dr), -1 if dr >= 5 else 1 if dr <= -5 else 0), _row("توقعات التضخم", bp(b, db)),
                 _row("التضخم المتوقع بعد 5 سنوات", f"{d['f5'][-1][1]:.2f}%" if d.get("f5") else None), _row("المنحنى 10س ناقص 3 أشهر", f"{c3[-1][1]:+.2f}" if c3 else None, -1 if c3 and c3[-1][1] < 0 else 0)], t + ".")


def credit(d):
    j = _joint(d, "ig", "hy")
    if not j:
        return None
    (i, di), (h, dh) = j[1]
    wide = lambda a, b: a >= 5 and b >= 15
    t = "الفروق تتسع في الشركات القوية والضعيفة معاً: ضغط ائتمان عام" if wide(di, dh) else "الضغط في الشركات الضعيفة وحدها، ولم يصل إلى القوية" if dh >= 15 else \
        "الفروق تضيق: الائتمان يرتاح" if dh <= -15 else "الائتمان هادئ هذا الأسبوع"
    return _sec("credit", "الائتمان من الداخل", f"{int(j[0][8:])}/{int(j[0][5:7])}، التغيّر خلال 5 أيام بالنقاط",
                [_row("الشركات القوية", f"{i:.2f}% ({di:+d})", -1 if di >= 5 else 1 if di <= -5 else 0), _row("الشركات الضعيفة", f"{h:.2f}% ({dh:+d})", -1 if dh >= 15 else 1 if dh <= -15 else 0)], t + ".")


def reserves(d):
    r, g = d.get("res"), d.get("tga")
    a, b = chg(r, 4), chg(g, 4)
    if a is None or b is None:
        return None
    pc = a / (r[-1][1] - a) * 100
    bn = lambda v: f"{v / 1000:+,.0f} مليار"
    t = ("احتياطيات البنوك تغيّرت أقل من 1.5% خلال شهر: لا أثر يُذكر" if abs(pc) < 1.5 else "احتياطيات البنوك زادت: سيولة أكثر في النظام" if pc > 0 else "احتياطيات البنوك نقصت: سيولة أقل في النظام")
    if abs(b) >= 50000:
        t += "، وحساب الخزانة " + ("سحب سيولة من السوق" if b > 0 else "ضخ سيولة في السوق")
    return _sec("res", "السيولة من الداخل", f"{day(r)}، التغيّر خلال 4 أسابيع", [_row("احتياطيات البنوك", f"{r[-1][1] / 1e6:.2f} ترليون ({pc:+.1f}%)", 0 if abs(pc) < 1.5 else 1 if pc > 0 else -1),
                                                                         _row("حساب الخزانة", f"{g[-1][1] / 1e3:,.0f} مليار ({bn(b)})", -1 if b >= 50000 else 1 if b <= -50000 else 0)], t + ".")


def housing(d):
    p, s, e = (d.get(k) for k in ("permit", "start", "sales"))
    a, b, c = mm(p), mm(s), mm(e)
    if a is None or b is None:
        return None
    ya = yy(p)
    t = "التراخيص تسبق البناء، وهي " + ("تنزل: البناء القادم أضعف" if a < -2 else "ترتفع: البناء القادم أقوى" if a > 2 else "شبه ثابتة")
    f = lambda v: 0 if v is None or abs(v) < 2 else 1 if v > 0 else -1
    k = lambda r, v: None if v is None else f"{r[-1][1]:,.0f} ألف ({_p(v)})"
    return _sec("house", "السكن من الداخل", mon(p), [_row("التراخيص", k(p, a), f(a)), _row("التراخيص عن سنة", _p(ya), f(ya)), _row("بدء البناء", k(s, b), f(b)),
                                                   _row("مبيعات القائم", None if c is None else f"{e[-1][1] / 1e6:.2f} مليون ({_p(c)})", f(c))], t + ".")


def other(d):
    t, c = d.get("trade"), d.get("cap")
    a = None if at(t, 0) is None or at(t, 1) is None else at(t) - at(t, 1)
    b = None if at(c, 0) is None or at(c, 1) is None else at(c) - at(c, 1)
    if a is None or b is None:
        return None
    r = "العجز التجاري " + ("اتسع، وهذا يُطرح من الناتج المحلي" if a < -2000 else "ضاق، وهذا يُضاف إلى الناتج المحلي" if a > 2000 else "شبه ثابت")
    r += "، واستغلال المصانع " + ("مرتفع وقد يضغط على الأسعار" if c[-1][1] >= 80 else "دون 80%: لا ضغط أسعار من جهة الإنتاج")
    return _sec("trade", "التجارة والمصانع", f"{mon(t)} و{mon(c)}", [_row("الميزان التجاري", f"{t[-1][1] / 1000:,.1f} مليار ({a / 1000:+.1f})", 1 if a > 2000 else -1 if a < -2000 else 0),
                                                                 _row("استغلال المصانع", f"{c[-1][1]:.1f}% ({b:+.1f})")], r + ".")


def build(d):
    out = []
    for f in (yields, credit, reserves, inflation, jobs, gdp, retail, housing, other):
        try:
            s = f(d)
            if s:
                out.append(s)
        except Exception as e:  # noqa: BLE001
            print(f"داخل الرقم: تعذّر {f.__name__}: {type(e).__name__} {e}")
    return out


def get(state, now, fetch):
    """مرة كل 12 ساعة؛ عند الفشل تبقى آخر نسخة حتى 5 أيام. fetch(now, days, series) -> (بيانات، مشاكل)."""
    c = state.get("inside") or {}
    age = now - datetime.fromisoformat(c["at"]) if c.get("at") else timedelta(days=99)
    if age < timedelta(hours=TTL_H):
        return c["v"]
    try:
        v = build(fetch(now, 800, SERIES)[0])
    except Exception as e:  # noqa: BLE001
        print("داخل الرقم: تعذّر الجلب:", e)
        v = []
    if len(v) >= 5:
        state["inside"] = {"at": now.isoformat(), "v": v}
        return v
    return c.get("v", []) if age < timedelta(days=5) else v
