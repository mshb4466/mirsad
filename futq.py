#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
مِرصاد — بديل أسعار العقود الآجلة حين تنقطع شموع الدقائق من Yahoo (حدث في 30/12/2026 لكل العقود: ES وNQ والذهب والنفط).
الشموع الساعية ومعها آخر سعر مختوم بوقته تبقى متاحة؛ منها:
1) زوج متزامن (العقد مع المؤشر أو الصندوق) لحساب الفرق والنسبة.
2) سلسلة دقائق بديلة: حركة الصندوق المقابل (SPY وQQQ وGLD وUSO، مع ما قبل الافتتاح وما بعد الإغلاق) مضروبة بآخر نسبة متزامنة.
"""
from datetime import timedelta, timezone

PROXY = {"ES=F": "SPY", "NQ=F": "QQQ", "GC=F": "GLD", "CL=F": "USO"}


def _hist(sym, period, interval, **k):
    import yfinance as yf
    h = yf.Ticker(sym).history(period=period, interval=interval, auto_adjust=False, **k).dropna(subset=["Close"])
    return [(t.to_pydatetime().astimezone(timezone.utc), float(v)) for t, v in h["Close"].items()]


def stamped(bars):
    """[(بداية الساعة، إغلاق)] ⇒ [(الدقيقة التي يخصها السعر، السعر)].
    إغلاق ساعة مكتملة = سعر دقيقتها الأخيرة. آخر صف: إن حمل دقائق أو ثواني فهو سعر مختوم بوقته، وإلا فساعته لم تكتمل ولا يُعرف وقت سعره فيُترك."""
    out = []
    for i, (t, v) in enumerate(bars):
        if i == len(bars) - 1:
            if t.minute or t.second:
                out.append((t.replace(second=0, microsecond=0), v))
        elif not (t.minute or t.second):
            m = t + timedelta(minutes=59)
            if bars[i + 1][0] > m:
                out.append((m, v))
    return out


def match(fut, cash):
    """آخر دقيقة مشتركة: (t, سعر العقد، سعر المقابل) أو None."""
    c = {t.replace(second=0, microsecond=0): v for t, v in cash}
    for t, v in reversed(fut):
        if t in c:
            return t, v, c[t]
    return None


def pair(sym, other, hist=_hist):
    return match(stamped(hist(sym, "1mo", "1h")), hist(other, "5d", "1m"))


def intraday(sym, period="2d", interval="5m", hist=_hist):
    """سلسلة بديلة لعقد بلا شموع دقائق، أو [] إن لم يتوفر مقابل."""
    other = PROXY.get(sym)
    p = pair(sym, other, hist) if other else None
    if not p or not p[2]:
        return []
    r = p[1] / p[2]
    return [(t, v * r) for t, v in hist(other, period, interval, prepost=True)]


def candles(sym, period="7d", interval="5m", hist=_hist):
    """شموع كاملة بديلة (فتح وأعلى وأدنى وإغلاق وحجم) من الصندوق المقابل بمقياس العقد، بوسم proxy. الحجم حجم الصندوق."""
    import yfinance as yf
    other = PROXY.get(sym)
    p = pair(sym, other, hist) if other else None
    if not p or not p[2]:
        return []
    r = p[1] / p[2]
    h = yf.Ticker(other).history(period=period, interval=interval, auto_adjust=False, prepost=True).dropna(subset=["Close"])
    return [{"t": t.to_pydatetime().astimezone(timezone.utc), "o": float(x["Open"]) * r, "h": float(x["High"]) * r, "l": float(x["Low"]) * r,
             "c": float(x["Close"]) * r, "v": float(x["Volume"]), "proxy": other} for t, x in h.iterrows()]
