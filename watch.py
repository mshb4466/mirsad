#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
مِرصاد — مراقبة المرصاد لنفسه: أي مصدر يتوقف تصل عنه رسالة تيليجرام ويُكتب في health.watch للصفحة، ورسالة أخرى حين يرجع.
فحصان متتاليان (حوالي ربع ساعة) قبل أي رسالة، حتى لا يُزعجك تعثّر عابر. لا تكرار ما دام العطل نفسه قائماً.
"""
import csv
import json
import os
from datetime import datetime, time, timedelta

import backup
import collector as c
from auction import et

NEED, LIVE_MAX, GAMMA_MAX, RUN_MAX = 2, 75, 60, 75            # عدد الفحوص، ودقائق العمر المسموح
BAD_SHARE = 0.25                                            # ربع رموز Yahoo فأكثر = عطل لا تعثّر رمز
KNOWN = {"gamma_eurusd"}                                     # متوقف من أصله منذ 23/11/2026 ومعروف: لا رسالة عنه
ASSET = {"nq": "ناسداك", "gold": "الذهب", "oil": "النفط", "btc": "بيتكوين", "eurusd": "اليورو دولار", "eurjpy": "اليورو ين", "eurgbp": "اليورو باوند", "eurnzd": "اليورو نيوزلندي"}
MISC = {"prices": "أسعار الأصول الأخرى", "funding": "تمويل بيتكوين", "calendar": "تقويم الأصول الأخرى", "earnings": "أرباح الشركات", "hourly": "أسعار الأصول بالساعة",
        "cot": "تمركز المؤسسات للأصول الأخرى"}


def _iso(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None


def trading_day(d):
    return d.weekday() < 5 and d.isoformat() not in c.HOLIDAYS


def close_of(d):
    return time(13, 0) if d.isoformat() in c.EARLY_CLOSE else time(16, 0)


def futures_open(now):
    """العقود تتداول الآن، ومضت ساعة على آخر افتتاح. أيام العطل لا تُراقب (تداول متقطع)."""
    n = et(now)
    d, t = n.date(), n.time()
    if d.isoformat() in c.HOLIDAYS or n.weekday() == 5:
        return False
    if n.weekday() == 6:
        return t >= time(19, 15)
    if t >= time(19, 15):
        return n.weekday() != 4 and (d + timedelta(days=1)).isoformat() not in c.HOLIDAYS
    return t < (time(13, 0) if d.isoformat() in c.EARLY_CLOSE else time(17, 0))


def gamma_window(now):
    """داخل الجلسة بعد 45 دقيقة من الافتتاح، حتى الإغلاق."""
    n = et(now)
    return trading_day(n.date()) and time(10, 15) <= n.time() <= close_of(n.date())


def _hm(t):
    return (t + timedelta(hours=3)).strftime("%H:%M %d/%m")


def _levels_at(path):
    try:
        with open(path, encoding="utf-8") as f:
            return _iso(next(csv.reader(f))[1])
    except Exception:  # noqa: BLE001
        return None


def _json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return {}


def checks(now, report, events, intr, state, root="."):
    """[{key, name, ok, why, effect, backup}]. لا يُضاف فحص خارج وقته (السوق مغلق): يبقى حاله كما كان."""
    out, probs = [], [str(p) for p in (report or {}).get("problems") or []]

    def add(key, name, ok, why="", effect="", alt=""):
        out.append({"key": key, "name": name, "ok": bool(ok), "why": why, "effect": effect, "backup": alt})
    if futures_open(now):
        s = (intr or {}).get("es") or []
        last = s[-1][0] if s else None
        ok = bool(last) and now - last <= timedelta(minutes=LIVE_MAX)
        add("live", "السعر الحي للعقود", ok, f"آخر سعر {_hm(last)}" if last else "لا أسعار", "تنبيهات الحركة المفاجئة وتأكيد السوق متوقفة")
    fails = [p for p in probs if p.startswith("تعذّر جلب") and "(" in p.split(":")[0] and "FRED" not in p]
    alt = [p for p in probs if p.startswith("أسعار من مصدر بديل")]
    main = any(f"تعذّر جلب {k} (" in p for p in fails for k in ("es", "vix", "y10", "dxy"))
    add("prices", "أسعار Yahoo اليومية", not (main or len(fails) >= BAD_SHARE * len(c.SYMBOLS)), f"تعذّر {len(fails)} رمزاً", "التقييم يعتمد على البديل وآخر إغلاق", "؛ ".join(alt))
    st, y_alt = state.get("fred_stale"), [p for p in probs if p.startswith("عوائد من مصدر بديل")]
    add("fred", "بيانات الاقتصاد والعوائد (FRED)", not st and not y_alt, f"{(st or {}).get('n', 0)} سلسلة من آخر نسخة محفوظة" if st else "السلاسل الأصلية لم تصل",
        "الأرقام حقيقية لكنها من آخر نسخة محفوظة", "؛ ".join(y_alt))
    if gamma_window(now):
        g = _json(os.path.join(root, "gamma", "latest.json"))
        at, lv = _iso(g.get("snapshot_utc")), _levels_at(os.path.join(root, "gamma", "levels_es.csv"))
        lim = timedelta(minutes=GAMMA_MAX)
        add("gamma", "خريطة الغاما", at and now - at <= lim, f"آخر لقطة {_hm(at)}" if at else "لا لقطة", "المستويات المعروضة قديمة")
        add("levels", "مستويات الغاما على سعر ES", lv and now - lv <= lim, f"آخر ملف {_hm(lv)}" if lv else "لا ملف", "لا تعتمد على ملف المستويات في المنصة حتى يرجع")
    cal = any("التقويم الاقتصادي من نسخة محفوظة" in p for p in probs)
    add("calendar", "تقويم الأحداث", bool(events) and not cal, "لم يصل التقويم" if not events else "من نسخة محفوظة", "قد تفوتك مواعيد تغيّرت")
    has = bool((report or {}).get("news") or (report or {}).get("geo"))
    add("news", "الأخبار", has and not backup.news_used(), "عناوين Google لم تصل", "", "CNBC وMarketWatch وYahoo" if has and backup.news_used() else "")
    bad, seen = {}, _json(os.path.join(root, "assets_state.json")).get("sources") or {}
    for k, v in seen.items():
        if k in KNOWN or not isinstance(v, dict):
            continue
        kind, _, a = k.partition("_")
        key, name = (("a_" + kind, {"gamma": "غاما الأصول الأخرى", "news": "أخبار الأصول الأخرى"}[kind]) if kind in ("gamma", "news") else
                     ("a_" + k, MISC[k]) if k in MISC else ("a_rates", "عوائد أوروبا واليابان وبريطانيا"))
        b = bad.setdefault(key, {"name": name, "bad": []})
        if not v.get("ok"):
            b["bad"].append(ASSET.get(a, k))
    for key, b in bad.items():
        add(key, b["name"], not b["bad"], "متوقف: " + "، ".join(b["bad"]) if b["bad"] else "", "اللوحات المعنية تعرض آخر قيمة")
    return out


def update(state, rows, now):
    """يحدّث الحالة ويعيد (القائمة المعروضة، الرسائل)."""
    box, down, back = state.setdefault("watch", {}), [], []
    for r in rows:
        e = box.get(r["key"])
        if r["ok"]:
            if e and e.get("told"):
                e["good"] = e.get("good", 0) + 1
                if e["good"] >= NEED:
                    back.append((r, e))
                    box.pop(r["key"])
            else:
                box.pop(r["key"], None)
            continue
        if not e:
            e = box[r["key"]] = {"since": now.isoformat(), "n": 0}
        e.update(n=e["n"] + 1, good=0, name=r["name"], why=r["why"], effect=r["effect"], backup=r["backup"])
        if e["n"] >= NEED and not e.get("told"):
            e["told"] = now.isoformat()
            down.append(r)
    view = [{"key": k, **{x: e.get(x, "") for x in ("name", "why", "effect", "backup", "since")}} for k, e in box.items() if e.get("told")]
    msgs = []
    if down:
        L = ["🔴 المرصاد: مصدر توقف" if len(down) == 1 else f"🔴 المرصاد: {len(down)} مصادر توقفت"]
        for r in down:
            L += ["", f"• {r['name']}: {r['why']}"]
            L.append(f"  البديل يعمل الآن: {r['backup']}" if r["backup"] else f"  {r['effect']}" if r["effect"] else "")
        msgs.append("\n".join(x for i, x in enumerate(L) if x or i == 1 or L[i + 1:i + 2]) + "\n\nتصلك رسالة حين يرجع.")
    if back:
        L = ["🟢 المرصاد: رجع يعمل"]
        for r, e in back:
            m = int((now - datetime.fromisoformat(e["since"])).total_seconds() // 60)
            L.append(f"• {r['name']} (توقف {m} دقيقة)" if m < 120 else f"• {r['name']} (توقف {m / 60:.0f} ساعات)")
        msgs.append("\n".join(L))
    return view, msgs


def runner_alive(now, root="."):
    """يُستدعى من جمع الغاما (عمل مستقل): هل توقف المرصاد نفسه؟ يعيد رسالة أو None، مرة واحدة لكل توقف."""
    n = et(now)
    last = _iso((_json(os.path.join(root, "state.json")).get("last_run_ok") or {}).get("at"))
    path = os.path.join(root, "gamma", "watch.json")
    told = _json(path).get("told")
    dead = trading_day(n.date()) and time(8, 0) <= n.time() <= time(17, 0) and last and now - last > timedelta(minutes=RUN_MAX)
    if bool(dead) == bool(told) or (not dead and last and now - last > timedelta(minutes=RUN_MAX)):
        return None
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"told": now.isoformat()} if dead else {}, f)
    return f"🔴 المرصاد نفسه لم يتحدث منذ {_hm(last)}. كل ما على الصفحة قديم حتى تصلك رسالة الرجوع." if dead else "🟢 المرصاد رجع يتحدث."
