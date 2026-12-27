# -*- coding: utf-8 -*-
"""
مِرصاد — أرباح الشركات المؤثرة: الموعد، المتوقع، الفعلي، المفاجأة، ورد فعل السهم. للعرض والمخاطرة فقط، لا تغيّر الاتجاه.

- المصدر: Yahoo عبر yfinance (غير رسمي). ربح السهم (EPS) بالدولار.
- الأثر بحسب الكتاب (61.1): ربح أعلى والسهم صعد = داعم، أقل والسهم نزل = ضغط، تعارضهما = مختلط لأن السوق رفض النتيجة.
- توقعات الشركة (guidance) كلام لا رقم: لا مصدر رقمياً مجانياً، فتبقى عناوين أخبار.
"""
from datetime import datetime, timedelta, timezone

import collector as c

try:
    from zoneinfo import ZoneInfo
    NY = ZoneInfo("America/New_York")
except Exception:  # pragma: no cover
    NY = timezone.utc

BACK_D, AHEAD_D = 10, 21
MIN_SURPRISE, MIN_MOVE = 1.0, 1.0        # % — أقل من ذلك «قريب من المتوقع» أو «بلا حركة تُذكر» (تقديري)


def _num(x):
    try:
        x = float(x)
        return None if x != x else x
    except (TypeError, ValueError):
        return None


def session_of(t):
    """قبل الافتتاح / بعد الإغلاق من ساعة نيويورك؛ None إن كانت الساعة غير محددة (منتصف الليل) أو داخل الجلسة."""
    m = t.hour * 60 + t.minute
    return "after" if m >= 960 else "before" if 0 < m <= 570 else None


def move_after(closes, day, ses):
    """حركة السهم % في أول جلسة بعد الإعلان. closes: [(تاريخ، إغلاق)]. None إن لم تأت الجلسة أو لم يُعرف وقت الإعلان."""
    if ses not in ("before", "after"):
        return None
    i = next((k for k, (d, _) in enumerate(closes) if (d > day if ses == "after" else d >= day)), None)
    return None if not i else round((closes[i][1] / closes[i - 1][1] - 1) * 100, 2)


def effect(surprise, move):
    if surprise is None:
        return None, ""
    if move is None:
        return "wait", "بانتظار رد فعل السهم"
    s, m = (0 if abs(v) < t else 1 if v > 0 else -1 for v, t in ((surprise, MIN_SURPRISE), (move, MIN_MOVE)))
    if s and m and s != m:
        return "mixed", "الربح أعلى من المتوقع والسهم نزل: السوق رفض النتيجة" if s > 0 else "الربح أقل من المتوقع والسهم صعد: السوق ينظر إلى أمر آخر"
    if s and s == m:
        return ("bull" if s > 0 else "bear"), ""
    return "mixed", "أثر محدود"


def rows_for(sym, table, closes, now):
    """table: [(وقت نيويورك، متوقع، فعلي)]."""
    out = []
    for t, est, act in table:
        if not timedelta(days=-BACK_D) <= t.astimezone(timezone.utc) - now <= timedelta(days=AHEAD_D):
            continue
        ses, est, act = session_of(t), _num(est), _num(act)
        sur = round((act - est) / abs(est) * 100, 1) if est and act is not None else None
        mv = move_after(closes, t.date().isoformat(), ses) if act is not None else None
        ef, why = effect(sur, mv)
        out.append({"t": sym, "name": NAMES.get(sym, sym), "mag7": sym in c.MAG7, "at": t.astimezone(timezone.utc).isoformat(), "day": t.date().isoformat(),
                    "session": ses, "est": None if est is None else round(est, 2), "act": None if act is None else round(act, 2),
                    "surprise": sur, "move": mv, "effect": ef, "why": why})
    return out


NAMES = {"AAPL": "أبل", "MSFT": "مايكروسوفت", "NVDA": "إنفيديا", "AMZN": "أمازون", "GOOGL": "ألفابت", "META": "ميتا", "TSLA": "تسلا",
         "JPM": "جيه بي مورغان", "GS": "غولدمان", "MS": "مورغان ستانلي", "C": "سيتي", "BAC": "بنك أمريكا", "WFC": "ويلز فارغو"}


def fetch(now):
    import yfinance as yf
    out, bad = [], 0
    for sym in c.MAG7 + c.BANKS:
        try:
            tk, table = yf.Ticker(sym), []
            try:
                df = tk.get_earnings_dates(limit=8)
                table = [(i.to_pydatetime().astimezone(NY), r.get("EPS Estimate"), r.get("Reported EPS")) for i, r in df.iterrows()]
            except Exception:  # noqa: BLE001
                cal = tk.calendar or {}                 # بديل: الموعد والمتوقع فقط، بلا ساعة
                table = [(datetime(d.year, d.month, d.day, tzinfo=NY), cal.get("Earnings Average"), None) for d in (cal.get("Earnings Date") or [])[:1]]
            h = tk.history(period="1mo", interval="1d", auto_adjust=False)["Close"].dropna()
            out += rows_for(sym, table, [(i.date().isoformat(), float(v)) for i, v in h.items()], now)
        except Exception:  # noqa: BLE001
            bad += 1
    if bad > 6:
        raise ValueError(f"تعذّرت أرباح {bad} شركة")
    return sorted(out, key=lambda r: r["at"])


def ttl(rows, now):
    """دقائق صلاحية النسخة: قصيرة إن مرّ موعد خلال 36 ساعة ولم يكتمل رقمه أو رد فعله، وإلا 6 ساعات."""
    for r in rows or []:
        age = now - datetime.fromisoformat(r["at"])
        if timedelta(0) <= age <= timedelta(hours=36) and (r["act"] is None or r["move"] is None):
            return 25
    return 360


def soon(rows, now, hours=48):
    """شركات السبعة الكبار التي تعلن خلال hours ساعة."""
    return [r["t"] for r in rows or [] if r["mag7"] and r["act"] is None and timedelta(hours=-6) <= datetime.fromisoformat(r["at"]) - now <= timedelta(hours=hours)]
