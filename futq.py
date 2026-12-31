#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
مِرصاد — إكمال أسعار العقود الآجلة حين يتأخر Yahoo.
منذ 30/12/2026: طلب شموع العقود بنطاق 1–5 أيام يعود فارغاً، ونطاق 7 أيام يعمل لكن آخره متأخر أكثر من ساعة أحياناً.
extend يكمل الذيل الناقص فقط بحركة الصندوق المقابل (SPY وQQQ وGLD وUSO) موصولةً بآخر سعر فعلي للعقد في الدقيقة نفسها. الأسعار الفعلية لا تُمس.
"""
from datetime import datetime, timedelta, timezone

PROXY = {"ES=F": "SPY", "NQ=F": "QQQ", "GC=F": "GLD", "CL=F": "USO"}
LATE = timedelta(minutes=20)


def _candles(sym):
    import yfinance as yf
    h = yf.Ticker(sym).history(period="2d", interval="5m", auto_adjust=False, prepost=True).dropna(subset=["Close"])
    return [{"t": t.to_pydatetime().astimezone(timezone.utc), "o": float(x["Open"]), "h": float(x["High"]), "l": float(x["Low"]),
             "c": float(x["Close"]), "v": float(x["Volume"])} for t, x in h.iterrows()]


def extend(bars, sym, now=None, fetch=_candles):
    """bars: شموع 5 دقائق للعقد [{"t","o","h","l","c","v"}]. يعيدها كما هي إن كانت حديثة أو لا مقابل أو لا شمعة مشتركة للوصل."""
    now = now or datetime.now(timezone.utc)
    if not bars or sym not in PROXY or now - bars[-1]["t"] <= LATE:
        return bars
    try:
        px = {b["t"]: b for b in fetch(PROXY[sym])}
    except Exception:  # noqa: BLE001
        return bars
    last = bars[-1]
    join = px.get(last["t"])
    if not join or not join["c"]:
        return bars
    r = last["c"] / join["c"]
    tail = [px[t] for t in sorted(px) if last["t"] < t <= now]
    return bars + [dict({k: b[k] * r for k in "ohlc"}, t=b["t"], v=0.0, proxy=PROXY[sym]) for b in tail]
