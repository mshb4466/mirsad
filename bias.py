# -*- coding: utf-8 -*-
"""
مِرصاد — الانحياز الماكروي لـ ES (قاعدي شفاف، منفصل عن مقياس المخاطر).

ما هو: متوسط مرجَّح لإشارات ماكروية، كل إشارة في [-1, +1] حيث موجب = داعم لـ ES وسالب = ضاغط.
ما ليس هو: ليس نموذجاً إحصائياً مُدرَّباً ولا توقعاً لاتجاه اليوم. الأوزان وحدود التطبيع **أحكام تقديرية غير معايَرة**
ولم تُختبر على بيانات تاريخية. الغرض: خلاصة مفهومة قابلة للتفكيك (كل مكوّن يظهر بمساهمته).
إن نقصت التغطية عن الحد الأدنى يُرجع «غير متاح» بدل رقم مضلّل.
لا يغيّر معادلات المخاطر. فشل ناعم.
"""

import gaps

MIN_COVERAGE = 0.5      # أدنى وزن متاح (من 1.0) لإصدار انحياز
LABEL_T = 0.25          # حدّ الداعم/الضاغط

# الوزن، ثم الاسم
W = {
    "fed": (0.25, "ميل الفدرالي من البيانات"),
    "gap": (0.15, "تسعير السوق للفائدة مقابل البيانات"),
    "y10": (0.15, "العائد 10 سنوات (20 يوماً)"),
    "credit": (0.15, "الائتمان (فروق السندات عالية المخاطر)"),
    "dxy": (0.10, "الدولار (20 يوماً)"),
    "liq": (0.10, "السيولة الصافية (4 أسابيع)"),
    "oil": (0.05, "النفط (20 يوماً)"),
    "regime": (0.05, "النظام الاقتصادي"),
}
# المحرّك الأساسي لليوم يغيّر أوزان الانحياز (الكتاب: «الوزن يتبع المحرّك الحالي» و«لا أوزان دائمة»).
# وزن «ميل الفدرالي» لا يُرفع لمحرّك إصدار لأن الإصدار نفسه يدخل مكوّناً مستقلاً ويُخصم نصف وزن الفدرالي (لا عدّ مزدوج).
# المضاعفات تقديرية غير معايَرة؛ بعد تطبيقها يُعاد تطبيع المجموع كي لا تتغير حصة الإصدارات.
_HAWK_LEAD = {"gap": 1.3, "y10": 1.3, "dxy": 1.3, "credit": 0.8, "liq": 0.8, "oil": 0.8, "regime": 0.8}
LEAD_MULT = {
    "inflation": _HAWK_LEAD,
    "rate": _HAWK_LEAD,
    "labor": {"gap": 1.2, "y10": 1.2, "dxy": 1.2, "regime": 0.9},
    "growth": {"regime": 1.6, "credit": 1.2, "fed": 0.9},
    "credit": {"credit": 2.0, "liq": 1.2, "fed": 0.7, "gap": 0.8},
    "geo": {"oil": 2.5, "dxy": 1.3, "credit": 1.2, "fed": 0.7, "gap": 0.7},
}
LEAD_NAME = {"inflation": "التضخم", "rate": "قرار الفدرالي", "labor": "سوق العمل", "growth": "النمو",
             "credit": "ضغط الائتمان", "geo": "صدمة عرض/جيوسياسة"}
KIND_LEAD = {"infl": "inflation", "rate": "rate", "labor": "labor", "unemp": "labor", "growth": "growth"}

REGIME_S = {"goldilocks": 0.6, "slowdown": 0.1, "mixed": 0.0, "transition": 0.0, "overheating": -0.5, "stagflation": -1.0}


def clip(x, lo=-1.0, hi=1.0):
    return max(lo, min(hi, x))


def _chg(prices, key, n=20, pct=True):
    """تغيّر آخر n يوم تداول من closes: نسبة % أو فرق مطلق. None إن قصرت البيانات."""
    cl = ((prices or {}).get(key) or {}).get("closes") or []
    if len(cl) < max(10, n // 2 + 1):
        return None
    k = min(n, len(cl) - 1)
    a, b = cl[-1][1], cl[-1 - k][1]
    if not b:
        return None
    return (a / b - 1) * 100 if pct else (a - b)


def lead_driver(fred, drivers=None, releases=None):
    """المحرّك الأساسي الآن: (مفتاح, اسم) أو None. الأولوية: إصدار موثّق مؤثر، ثم ضغط ائتماني، ثم صدمة عرض.
    بلا محرّك واضح تبقى الأوزان الأساسية (لا نخترع محرّكاً)."""
    rel = releases or {}
    groups = rel.get("groups") or []
    if groups and rel.get("weight", 0) > 0:
        top = max(groups, key=lambda g: g.get("importance", 0))
        k = KIND_LEAD.get(top.get("kind"))
        if k:
            return k, LEAD_NAME[k]
    oas = [v for _, v in ((fred or {}).get("hy_oas") or [])]
    if oas and (oas[-1] >= 5.0 or (len(oas) >= 6 and oas[-1] - oas[-6] >= 0.3)):
        return "credit", LEAD_NAME["credit"]
    if any(d.get("key") == "oil" and d.get("cause") == "supply" for d in (drivers or [])):
        return "geo", LEAD_NAME["geo"]
    return None


def _fred_chg_bp(fred, key, n=20):
    s = [v for _, v in ((fred or {}).get(key) or [])]
    if len(s) < 10:
        return None
    k = min(n, len(s) - 1)
    return (s[-1] - s[-1 - k]) * 100


def yield_cause(prices, fred, bp):
    """سبب حركة العائد 10س بقواعد صريحة (الكتاب: الارتفاع نفسه يعني شيئاً مختلفاً حسب السبب).
    يُرجع (cause, نص): policy تسعير سياسة/تضخم، growth نمو، unclear بلا دليل، relief تراجع مريح، growth_fear تراجع خوفاً من التباطؤ، flat."""
    es, dxy = _chg(prices, "es", 20), _chg(prices, "dxy", 20)
    y2 = _fred_chg_bp(fred, "dgs2", 20)
    if bp >= 10:
        if es is not None and es >= 1.0 and (dxy is None or dxy < 1.0):
            return "growth", "الارتفاع مع صعود الأسهم دون الدولار: يشبه نمواً أقوى، أثره مشروط"
        if (y2 is not None and y2 >= 0.7 * bp) or (dxy is not None and dxy >= 1.0):
            return "policy", "الارتفاع تقوده السنتان أو يرافقه دولار أقوى: تسعير تشدد"
        return "unclear", "سبب الارتفاع غير واضح، خُفّض أثره إلى النصف"
    if bp <= -10:
        if es is not None and es <= -1.0:
            return "growth_fear", "الهبوط مع هبوط الأسهم: خوف من التباطؤ لا راحة، أثره مشروط"
        return "relief", ""
    return "flat", ""


def dxy_cause(prices, fred, d):
    """سبب حركة الدولار: يُعدّ ضاغطاً بكامل وزنه فقط إن أيّدته العوائد القصيرة/الطويلة أو ضعف الأسهم."""
    if d is None or d < 0.5:
        return "flat", ""
    y2 = _fred_chg_bp(fred, "dgs2", 20)
    y10 = _chg(prices, "y10", 20, pct=False)
    es = _chg(prices, "es", 20)
    ev = (y2 is not None and y2 >= 5) or (y10 is not None and y10 * 100 >= 10) or (es is not None and es <= -1.0)
    if ev:
        return "policy", ""
    return "unclear", "ارتفاع الدولار بلا تأييد من العوائد (قد يكون ملاذاً أو ضعفاً أوروبياً)، خُفّض أثره إلى النصف"


def signals(macro_view, prices, fred, regime, drivers=None):
    """{مفتاح: (إشارة [-1,1], ملاحظة)} للمتاح فقط."""
    out = {}
    m = macro_view or {}
    if m.get("lean") is not None:
        out["fed"] = (clip(-m["lean"]), f"ميل الفدرالي {m.get('label', '')} ({m['lean']:+.2f})")
    g = (m.get("gap") or {}).get("value")
    if g is not None:
        # فجوة موجبة = السوق يسعّر تيسيراً أكثر من البيانات = خطر مفاجأة متشددة = ضاغط
        out["gap"] = (clip(-g / 0.8), f"فجوة التسعير {g:+.2f} ({(m.get('gap') or {}).get('size', '')})")
    y = _chg(prices, "y10", 20, pct=False)
    if y is not None:
        bp = y * 100
        sy = clip(-bp / 40.0)
        cause, why = yield_cause(prices, fred, bp)
        if cause in ("growth", "growth_fear"):
            sy = 0.0
        elif cause == "unclear":
            sy *= 0.5
        out["y10"] = (sy, f"العائد 10س {bp:+.0f} نقطة أساس خلال 20 يوماً" + (f" — {why}" if why else ""))
    d = _chg(prices, "dxy", 20)
    if d is not None:
        sd = clip(-d / 3.0)
        cause, why = dxy_cause(prices, fred, d)
        if cause == "unclear":
            sd *= 0.5
        out["dxy"] = (sd, f"الدولار {d:+.1f}% خلال 20 يوماً" + (f" — {why}" if why else ""))
    o = _chg(prices, "oil", 20)
    if o is not None:
        # النفط لا يُحسب ضاغطاً بالاتجاه وحده: يُحسب بسبب الحركة (من عامل النفط). بلا سبب واضح = 0 (مشروط)
        cause = next((d.get("cause") for d in (drivers or []) if d.get("key") == "oil"), None)
        mag = clip(abs(o) / 15.0, 0.0, 1.0)
        if cause in ("supply", "demand_down"):
            out["oil"] = (-mag, f"النفط {o:+.1f}% خلال 20 يوماً — {'صدمة عرض' if cause == 'supply' else 'ضعف طلب'}")
        elif cause == "relief":
            out["oil"] = (mag, f"النفط {o:+.1f}% خلال 20 يوماً — يخفف ضغط التكلفة")
        else:
            out["oil"] = (0.0, f"النفط {o:+.1f}% خلال 20 يوماً — السبب غير واضح، أثره مشروط")
    nl = m.get("net_liquidity")
    if nl and nl.get("chg_pct") is not None:
        out["liq"] = (clip(nl["chg_pct"] / 3.0), f"السيولة الصافية {nl['chg_pct']:+.1f}% خلال 4 أسابيع")
    oas = (fred or {}).get("hy_oas")
    if oas:
        lvl = oas[-1][1]
        hist = [v for _, v in oas][-500:]
        # الكتاب: «لا حدّ رقمي عاماً»؛ المستوى يُقرأ نسبةً إلى تاريخ السلسلة نفسها، فإن قصر التاريخ يُقرأ التغيّر وحده
        if len(hist) >= 60:
            pct = sum(1 for v in hist if v <= lvl) / len(hist)
            s = clip(0.6 - 1.6 * pct)
            note = f"فروق الائتمان {lvl:.2f}% (أعلى من {pct:.0%} من تاريخها المتاح)"
        else:
            s = 0.0
            note = f"فروق الائتمان {lvl:.2f}% (التاريخ المتاح قصير، يُقرأ التغيّر فقط)"
        if len(oas) >= 6:
            w = lvl - oas[-6][1]
            if w >= 0.3:
                s -= 0.4
                note += f"، اتسعت {w:+.2f} خلال 5 أيام"
            elif w <= -0.3:
                s += 0.2
                note += f"، ضاقت {w:+.2f} خلال 5 أيام"
        out["credit"] = (clip(s), note)
    rk = (regime or {}).get("key")
    if rk in REGIME_S:
        out["regime"] = (REGIME_S[rk], (regime or {}).get("text") or rk)
    return out


def confirm(b, drivers):
    """هل تتفق حركة الأسواق الفعلية الآن (اتجاه العوامل) مع الانحياز؟ تأكيد/تعارض/غير حاسم/غير متاح."""
    ds = [d for d in (drivers or []) if d.get("tone") in ("bull", "bear")]
    if not b or not b.get("available") or not ds:
        return {"key": "na", "label": "غير متاح", "why": "لا يوجد انحياز أو لا توجد حركة اتجاهية كافية للمقارنة"}
    bull = sum(float(d.get("strength", 1) or 1) for d in ds if d["tone"] == "bull")
    bear = sum(float(d.get("strength", 1) or 1) for d in ds if d["tone"] == "bear")
    mk = (bull - bear) / (bull + bear)
    mt = "bull" if mk >= 0.25 else "bear" if mk <= -0.25 else "flat"
    bt = {"support": "bull", "pressure": "bear", "neutral": "flat"}[b["key"]]
    if bt == "flat" or mt == "flat":
        k, l = "mixed", "غير حاسم"
        w = "الانحياز مختلط" if bt == "flat" else "حركة الأسواق مختلطة"
    elif bt == mt:
        k, l, w = "yes", "الأسواق تؤكد", "حركة الدولار والعوائد والنفط وغيرها تسير في اتجاه الانحياز نفسه"
    else:
        k, l, w = "no", "الأسواق تعارض", "حركة الأسواق الآن عكس الانحياز الماكروي"
    return {"key": k, "label": l, "why": w, "market": round(mk, 2)}


def compute(macro_view, prices, fred, regime, drivers=None, releases=None):
    """قاموس الانحياز. available=False عند ضعف التغطية.
    releases: ملخص release_impact.build (الإصدارات الموثّقة فقط). يدخل مكوّناً مستقلاً «events» بوزن يتناسب مع أهمية الإصدارات
    (حدّه الأقصى release_impact.MAX_WEIGHT)، ويُخصم نصفه من وزن «ميل الفدرالي» لأن ركائز الفدرالي تقرأ البيانات نفسها (لا عدّ مزدوج).
    التغطية تُحسب على المكوّنات الأساسية فقط: وصول إصدار لا يرفع التغطية ولا يحجبها."""
    sig = signals(macro_view, prices, fred, regime, drivers)
    tot = sum(v[0] for v in W.values())
    wsum_base = sum(W[k][0] for k in sig)
    cov = wsum_base / tot if tot else 0.0
    base = {"available": False, "coverage": round(cov, 2), "known_gaps": gaps.KNOWN_GAPS, "method": "قاعدي شفاف: متوسط مرجَّح لإشارات ماكروية؛ الأوزان تقديرية غير معايَرة ولم تُختبر تاريخياً"}
    rel = releases or {}
    base["pending_release"] = [{"id": p.get("id"), "name": p.get("name"), "status_ar": p.get("status_ar", ""), "unsupported": bool(p.get("unsupported"))}
                               for p in (rel.get("pending") or [])]
    if cov < MIN_COVERAGE:
        base["label"] = "غير متاح"
        base["why"] = f"البيانات الماكروية غير كافية (التغطية {cov:.0%} < {MIN_COVERAGE:.0%})"
        base["components"] = []
        base["confirm"] = confirm(base, drivers)
        return base
    w = {k: W[k][0] for k in W}
    names = {k: W[k][1] for k in W}
    lead = lead_driver(fred, drivers, rel)
    if lead:
        for k, m in LEAD_MULT[lead[0]].items():
            if k in w:
                w[k] *= m
        sc = tot / sum(w.values())
        w = {k: v * sc for k, v in w.items()}
    if rel.get("signal") is not None and rel.get("weight", 0) > 0:
        sig["events"] = (rel["signal"], rel.get("note") or "الإصدارات الموثّقة")
        w["events"] = rel["weight"]
        names["events"] = "الإصدارات الاقتصادية الموثّقة"
        if "fed" in w:
            w["fed"] = max(0.0, w["fed"] - rel.get("fed_discount", 0.0))
    wsum = sum(w[k] for k in sig)
    score = sum(w[k] * sig[k][0] for k in sig) / wsum
    strong = [k for k in sig if abs(sig[k][0]) >= 0.2]
    sg = 1 if score >= 0 else -1
    agree = (sum(w[k] for k in strong if sig[k][0] * sg > 0) / sum(w[k] for k in strong)) if strong else 1.0
    if score >= LABEL_T:
        label, arrow, key = "داعم", "▲", "support"
    elif score <= -LABEL_T:
        label, arrow, key = "ضاغط", "▼", "pressure"
    else:
        label, arrow, key = "مختلط", "◆", "neutral"
    conf = "مرتفعة" if cov >= 0.8 and agree >= 0.75 else "متوسطة" if cov >= 0.6 and agree >= 0.55 else "منخفضة"
    comps = []
    for k in sorted(sig, key=lambda k: abs(w[k] * sig[k][0]), reverse=True):
        s = sig[k][0]
        comps.append({"key": k, "name": names[k], "signal": round(s, 2), "weight": round(w[k], 3),
                      "contribution": round(w[k] * s / wsum, 3),
                      "arrow": "▲" if s >= 0.2 else "▼" if s <= -0.2 else "◆",
                      "tone": "support" if s >= 0.2 else "pressure" if s <= -0.2 else "flat", "note": sig[k][1]})
    missing = [W[k][1] for k in W if k not in sig]
    top = [c for c in comps if c["tone"] != "flat"][:2]
    why = "؛ ".join(f"{c['name']} {c['arrow']}" for c in top) or "لا عامل حاسم"
    if lead:
        why = f"المحرّك الأساسي الآن: {lead[1]}؛ " + why
    base.update({"available": True, "score": round(score, 2), "label": label, "key": key, "arrow": arrow,
                 "confidence": conf, "agreement": round(agree, 2), "components": comps,
                 "lead": ({"key": lead[0], "name": lead[1]} if lead else None),
                 "missing": missing, "why": why})
    if "events" in sig:
        base["releases"] = {"weight": round(w["events"], 3), "fed_discount": rel.get("fed_discount", 0.0),
                            "market": rel.get("market"), "note": rel.get("note", "")}
    base["confirm"] = confirm(base, drivers)
    return base
