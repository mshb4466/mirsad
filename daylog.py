# -*- coding: utf-8 -*-
"""سجل الاتجاه اليومي: ماذا قال المرصاد قبل افتتاح نيويورك، وماذا فعل ES من الافتتاح إلى الإغلاق.
يُكتب في direction_log.csv وتُرسل رسالة واحدة بعد الإغلاق. لا يغيّر أي حساب ولا الشاشة. MOVE حدّ تقديري غير معايَر."""
import csv
import os
from datetime import date, datetime, time, timedelta

import collector as c
from auction import et

FILE = "direction_log.csv"
COLS = ["date", "said", "confidence", "noted_at", "open", "close", "chg_pct", "range_pct", "result", "top_name", "top_said", "top_result"]
MOVE = 0.4                      # أقل من هذا بين الافتتاح والإغلاق = يوم بلا اتجاه
OPEN, MIN_DAYS = time(9, 30), 10
TOP = {"support": "▲ داعم للصعود", "pressure": "▼ ضاغط للهبوط", "flat": "◆ مشروط (بلا اتجاه)"}
AR = {"support": "▲ داعم للصعود", "pressure": "▼ ضاغط للهبوط", "neutral": "◆ مختلط (بلا اتجاه)"}
DAYS = ("الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد")


def close_time(d):
    return time(13, 0) if str(d) in c.EARLY_CLOSE else time(16, 0)


def top_driver(bias):
    """رقم 1 في بطاقة «أهم ما يحرّك السوق»، بنفس ترتيب الشاشة (أكبر مساهمة مطلقة)."""
    cs = [x for x in (bias or {}).get("components") or [] if x and x.get("name")]
    return max(cs, key=lambda x: abs(x.get("contribution") or 0)) if cs else None


def note(state, now, verdict, bias=None):
    """آخر تقييم صالح قبل الافتتاح (06:00–09:30 نيويورك). بعد الافتتاح لا يُمسّ، حتى لا يُعدَّل الرأي بعد رؤية الحركة."""
    n = et(now)
    key = ((verdict or {}).get("bias") or {}).get("key")
    if n.weekday() > 4 or str(n.date()) in c.HOLIDAYS or not time(6, 0) <= n.time() < OPEN or not (verdict or {}).get("available") or key not in AR:
        return
    state.setdefault("daylog", {})[str(n.date())] = {"said": key, "confidence": verdict.get("confidence"), "noted_at": now.isoformat()}
    t = top_driver(bias)
    if t and t.get("tone") in TOP:
        state["daylog"][str(n.date())].update(top_name=t["name"], top_said=t["tone"])


def judge(said, chg):
    """صح/غلط لليوم ذي الاتجاه؛ flat = المرصاد أعطى اتجاهاً والسوق لم يتحرك (لا يُحتسب)."""
    move = 0 if abs(chg) < MOVE else 1 if chg > 0 else -1
    if said == "neutral":                    # لم يعطِ اتجاهاً: لا يُحسب له ولا عليه (طلب صاحب المشروع 31/12/2026)
        return "none"
    want = 1 if said == "support" else -1
    return "flat" if move == 0 else "ok" if move == want else "wrong"


def judge_top(said, chg):
    """العامل الأول وحده. flat = لا حكم (العامل بلا اتجاه، أو السوق لم يتحرك)."""
    return judge(said, chg) if said in ("support", "pressure") else "flat" if said else ""


def rows(path=FILE):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def message(r, hist):
    d, chg = date.fromisoformat(r["date"]), float(r["chg_pct"])
    said, res = r["said"], r["result"]
    did = f"{'صعد' if chg > 0 else 'هبط' if chg < 0 else 'بقي مكانه'} {abs(chg):.2f}%"
    head = {"ok": "✅ نعم، أفادك", "wrong": "❌ لا، كان عكس السوق", "none": "➖ لم يعطِ اتجاهاً اليوم، فلا يُحسب صحاً ولا غلطاً",
            "flat": "➖ لا حكم: السوق لم يأخذ اتجاهاً"}[res]
    out = [f"🌙 حصاد المرصاد — {DAYS[d.weekday()]} {d.day}/{d.month}", "", f"هل أفادك باتجاهه اليوم؟ {head}", "",
           f"• قال قبل الافتتاح: {AR[said]}" + (f"، الثقة {r['confidence']}" if r.get("confidence") else ""),
           f"• ما حدث: ES {did} من الافتتاح إلى الإغلاق ({float(r['open']):.2f} ← {float(r['close']):.2f})",
           f"• مدى الجلسة: {float(r['range_pct']):.2f}%"]
    if r.get("top_said"):
        th = {"ok": "✅ مع السوق", "wrong": "❌ عكس السوق", "flat": "➖ لا حكم"}[r["top_result"]]
        out.append(f"• العامل رقم 1: {r['top_name']} {TOP[r['top_said']]} — {th}")
    di = [x for x in hist if x["said"] != "neutral" and x["result"] in ("ok", "wrong")]
    ne = [x for x in hist if x["said"] == "neutral"]
    tally = []
    if di:
        tally.append(f"أيام الاتجاه: {sum(x['result'] == 'ok' for x in di)} صح من {len(di)}")
    if ne:
        tally.append(f"أيام «مختلط» (بلا حكم): {len(ne)}، تحرّك السوق بوضوح في {sum(abs(float(x['chg_pct'])) >= MOVE for x in ne)} منها")
    tp = [x for x in hist if x.get("top_result") in ("ok", "wrong")]
    if tp:                                  # المقارنة العادلة: عامل يقول «هابط» كل يوم يصيب بعدد أيام الهبوط لا أكثر
        tally.append(f"العامل رقم 1: {sum(x['top_result'] == 'ok' for x in tp)} صح من {len(tp)} (أيام الهبوط منها {sum(float(x['chg_pct']) < 0 for x in tp)})")
    out += ["", f"📒 السجل ({len(hist)} يوم): " + ("، ".join(tally) or "لا أيام محسومة بعد")]
    if len(hist) < MIN_DAYS:
        out.append("السجل قصير، لا تحكم عليه بعد.")
    return "\n".join(out)


def settle(state, now, bars, path=FILE):
    """يحسم الأيام التي أُغلقت جلستها. يُرجع رسائل الإرسال (رسالة واحدة لكل يوم، مرة واحدة)."""
    box, msgs = state.get("daylog") or {}, []
    for k in sorted(box):
        d, n = date.fromisoformat(k), et(now)
        end = datetime.combine(d, close_time(d), tzinfo=n.tzinfo)
        if n < end + timedelta(minutes=10):
            continue
        day = sorted((b for b in bars or [] if et(b["t"]).date() == d and OPEN <= et(b["t"]).time() < close_time(d)), key=lambda b: b["t"])
        if not day or et(day[0]["t"]).time() > time(9, 40) or end - et(day[-1]["t"]) > timedelta(minutes=20):
            if n > end + timedelta(days=4):          # لا بيانات كاملة: لا نخترع نتيجة
                box.pop(k)
            continue
        o, cl = day[0]["o"], day[-1]["c"]
        chg = (cl / o - 1) * 100
        e = box.pop(k)
        r = {"date": k, "said": e["said"], "confidence": e.get("confidence") or "", "noted_at": e["noted_at"], "open": f"{o:.2f}", "close": f"{cl:.2f}",
             "chg_pct": f"{chg:.2f}", "range_pct": f"{(max(b['h'] for b in day) - min(b['l'] for b in day)) / o * 100:.2f}", "result": judge(e["said"], chg),
             "top_name": e.get("top_name") or "", "top_said": e.get("top_said") or "", "top_result": judge_top(e.get("top_said"), chg)}
        hist = [x for x in rows(path) if x["date"] != k] + [r]
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLS, restval="")
            w.writeheader()
            w.writerows(hist)
        msgs.append(message(r, hist))
    return msgs
