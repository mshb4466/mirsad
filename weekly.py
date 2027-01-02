#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
مِرصاد — سياقك اليومي وتقرير الجمعة.
قبل الافتتاح يسألك البوت عن سياقك (هابط/صاعد/محايد). الجواب لا يُكتب في المستودع العام: تُحفظ بصمة لا تُقرأ إلا بتوكن البوت.
بعد إغلاق آخر يوم في الأسبوع تصل رسالة واحدة: العامل الأول، وسياقك، ومن كان الأقرب للسوق حين اختلفتما.
"""
import hashlib
import hmac
import json
import os
import urllib.request
from datetime import date, datetime, time, timedelta

import daylog
import deep
from auction import et
from watch import close_of, trading_day

ASK, LAST = time(9, 0), time(10, 0)                 # نصف ساعة قبل الافتتاح: 17:00 بغداد شتاءً (طلب صاحب المشروع) و16:00 صيفاً لأن الافتتاح يتقدم ساعة؛ ويُقبل الجواب حتى أول فحص بعد الافتتاح
AR = {"pressure": "▼ هابط", "support": "▲ صاعد", "neutral": "◆ محايد"}
WORDS = {"هابط": "pressure", "هبوط": "pressure", "صاعد": "support", "صعود": "support", "محايد": "neutral", "مختلط": "neutral"}
MIN = 10


def _tg(method, body, token=None):
    req = urllib.request.Request(f"https://api.telegram.org/bot{token or os.environ['TELEGRAM_TOKEN']}/{method}",
                                 data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def seal(day, said, key):
    return hmac.new(key.encode(), f"mirsad|{day}|{said}".encode(), hashlib.sha256).hexdigest()[:20]


def unseal(day, mark, key):
    return next((s for s in AR if hmac.compare_digest(seal(day, s, key), mark or "")), None)


def context(state, now, tg=_tg, token=None, chat=None):
    """يسأل مرة في يوم التداول ويجمع الجواب. فشل ناعم بالكامل."""
    token, chat = token or os.environ.get("TELEGRAM_TOKEN"), str(chat or os.environ.get("TELEGRAM_CHAT_ID") or "")
    n = et(now)
    d, box = n.date(), state.setdefault("ctx", {"days": {}})
    if not token or not chat or not trading_day(d) or not ASK <= n.time() <= LAST:
        return
    day = d.isoformat()
    if box.get("asked") == day:
        res = tg("getUpdates", {"offset": box.get("offset", 0), "timeout": 0, "allowed_updates": ["message", "callback_query"]}, token)
        said = None
        for u in res.get("result") or []:
            box["offset"] = u["update_id"] + 1
            q, m = u.get("callback_query"), u.get("message")
            who = str(((q or {}).get("message") or m or {}).get("chat", {}).get("id", ""))
            if who != chat:
                continue
            if q and str(q.get("data", "")).startswith(f"ctx|{day}|"):
                s = q["data"].split("|")[2]
                said = s if s in AR else said
            elif m and datetime.fromtimestamp(m.get("date", 0), now.tzinfo) >= now.replace(hour=0, minute=0, second=0, microsecond=0):
                said = WORDS.get((m.get("text") or "").strip(" .!؟"), said)
        if said:
            first = day not in box["days"]
            box["days"][day] = seal(day, said, token)
            for k in sorted(box["days"])[:-400]:
                box["days"].pop(k)
            tg("sendMessage", {"chat_id": chat, "text": f"{'سُجّل' if first else 'عُدّل'} سياقك لليوم: {AR[said]}"}, token)
    elif n.time() < time(9, 30):
        kb = [[{"text": AR[s], "callback_data": f"ctx|{day}|{s}"} for s in ("pressure", "neutral", "support")]]
        tg("sendMessage", {"chat_id": chat, "text": "شنو سياقك لليوم قبل الافتتاح؟\nاضغط قبل الافتتاح، ويصلك التأكيد خلال ربع ساعة.", "reply_markup": {"inline_keyboard": kb}}, token)
        box["asked"] = day


def last_day(d):
    """آخر يوم تداول في أسبوع هذا اليوم."""
    f = d + timedelta(days=4 - d.weekday())
    while not trading_day(f):
        f -= timedelta(days=1)
    return f


def _score(xs):
    w = [x for x in xs if x in ("ok", "wrong")]
    return f"{sum(x == 'ok' for x in w)} صح من {len(w)}" if w else "لا أيام محسومة"


def nearer(mine, top):
    """من الأقرب يوم اختلفا؟ يُقارن اليوم المحسوم للطرفين، أو لأحدهما مقابل طرف بلا اتجاه."""
    v = {"ok": 1, "flat": 0, "none": 0, "": 0, "wrong": -1}
    a, b = v.get(mine, 0), v.get(top, 0)
    return None if a == b else "me" if a > b else "top"


def report(rows, ctx, end, why=None):
    """rows من direction_log.csv، ctx = {يوم: اتجاه}. يعيد نص الرسالة أو None إن لم يكن في الأسبوع يوم مسجل."""
    start = end - timedelta(days=end.weekday())
    allr = [dict(r, ctx=ctx.get(r["date"]), ctx_res=daylog.judge(ctx[r["date"]], float(r["chg_pct"])) if ctx.get(r["date"]) else "") for r in rows]
    wk = [r for r in allr if start.isoformat() <= r["date"] <= end.isoformat()]
    if not wk:
        return None
    mark = {"ok": "✅", "wrong": "❌"}
    L = [f"📊 تقرير الأسبوع — من {start.day}/{start.month} إلى {end.day}/{end.month}", ""]
    for r in wk:
        d, chg = date.fromisoformat(r["date"]), float(r["chg_pct"])
        L.append(f"{daylog.DAYS[d.weekday()]}: ES {'صعد' if chg > 0 else 'هبط'} {abs(chg):.2f}%" + (" (بلا اتجاه)" if abs(chg) < daylog.MOVE else ""))
        if r.get("top_said"):
            L.append(f"  العامل الأول: {r['top_name']} {daylog.TOP[r['top_said']].split()[0]} {mark.get(r['top_result'], '➖')}")
        y = why(r["date"], chg) if why and abs(chg) >= daylog.MOVE else None
        if y:
            L.append(f"  السبب الأرجح: {y[0]}")
            r["why"] = y
        L.append(f"  سياقك: {AR[r['ctx']]} {mark.get(r['ctx_res'], '➖')}" if r["ctx"] else "  سياقك: لم يُسجَّل")

    def totals(rs):
        diff = [r for r in rs if r["ctx"] and r.get("top_said") and {"flat": "neutral"}.get(r["top_said"], r["top_said"]) != r["ctx"]]
        near = [nearer(r["ctx_res"], r["top_result"]) for r in diff]
        out = [f"• العامل الأول: {_score(r.get('top_result') for r in rs)}", f"• سياقك: {_score(r['ctx_res'] for r in rs)}",
               f"• اتجاه المرصاد العام: {_score(r['result'] for r in rs)}"]
        if diff:
            out.append(f"• اختلفتما في {len(diff)} يوم: الأقرب للسوق أنت {near.count('me')}، العامل الأول {near.count('top')}"
                       + (f"، بلا حكم {near.count(None)}" if None in near else ""))
        elif any(r["ctx"] for r in rs):
            out.append("• لم تختلفا في أي يوم")
        return out
    L += ["", "هذا الأسبوع"] + totals(wk)
    if len(allr) > len(wk):
        L += ["", f"منذ بداية السجل ({len(allr)} يوم)"] + totals(allr)
    if why:
        t = deep.lesson([(r.get("top_result"), r.get("top_name"), r.get("why")) for r in wk if r.get("top_result") in ("ok", "wrong")])
        if t:
            L += ["", "💡 الدرس", t]
    if len(allr) < MIN:
        L += ["", "السجل قصير، لا تبنِ عليه حكماً بعد."]
    return "\n".join(L)


def due(state, now, rows):
    """نهاية الأسبوع المستحقة للإرسال، أو None. ينتظر حسم آخر يوم، وبعد ساعتين يرسل بما توفر. الجمعة أو السبت تكفيان."""
    n = et(now)
    d = n.date()
    end = last_day(d if d.weekday() < 5 else d - timedelta(days=d.weekday() - 4))
    if state.get("weekly_sent") == end.isoformat() or d < end or d.weekday() == 6:
        return None
    after = d > end or n.time() >= close_of(end)
    settled = any(r["date"] == end.isoformat() for r in rows)
    late = d > end or n.time() >= (datetime.combine(end, close_of(end)) + timedelta(hours=2)).time()
    return end if after and (settled or late) else None


def run(state, now, send, path=daylog.FILE, token=None):
    rows = daylog.rows(path)
    end = due(state, now, rows)
    if not end:
        return False
    token = token or os.environ.get("TELEGRAM_TOKEN") or ""
    ctx = {k: unseal(k, v, token) for k, v in ((state.get("ctx") or {}).get("days") or {}).items()}
    msg = report(rows, {k: v for k, v in ctx.items() if v}, end, lambda d, x: deep.why(state, d, x))
    state["weekly_sent"] = end.isoformat()
    if msg:
        send(msg)
    return bool(msg)
