#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
مِرصاد — بقية مفاهيم الجزء الرابع للعرض فقط (لا تدخل أي درجة أو اتجاه):
قيادة القطاعات 60.2، تطرّف COT 66.4 و66.5، سبب التضخم 26، الخدمات بلا سكن 24، مراجعات الوظائف 28، متوسط الربع 38.1،
الإنتاج الصناعي 39، أيام سحب السيولة 58.5، السياسة والسيولة والظروف 65.1 مع تغيّر توقعات الأعضاء 53، ودرس اليوم 92.
"""
import csv
import io
import json
import os
import statistics
import urllib.parse
import zipfile
from datetime import date, datetime, timedelta

import backup
import collector as c
import cot
import inside as I

SERIES = {"sup": "CUSR0000SASL2RS", "wage": "CES0500000003", "rpce": "PCEC96", "energy": "CPIENGSL", "food": "CPIUFDSL", "core": "CPILFESL", "ip": "INDPRO", "ipm": "IPMAN", "ipu": "IPUTIL",
          "nfci": "NFCI", "ffu": "DFEDTARU", "walcl": "WALCL", "tga": "WTREGEN", "rrp": "RRPONTSYD", "nfp": "PAYEMS", "real": "DFII10", "hy": "BAMLH0A0HYM2",
          "rs": "RSAFS", "rs_a": "RSMVPD", "rs_g": "RSGASS", "rs_b": "RSBMGESD", "rs_f": "RSFSDP"}
SECT = {"XLK": ("التكنولوجيا", 1), "XLC": ("الاتصالات", 1), "XLY": ("السلع الكمالية", 1), "XLF": ("البنوك والمال", 1), "XLI": ("الصناعة", 1), "XLE": ("الطاقة", 0), "XLB": ("المواد", 0),
        "XLRE": ("العقار", 0), "XLV": ("الصحة", -1), "XLP": ("السلع الضرورية", -1), "XLU": ("الكهرباء والمياه", -1)}


# ───────── القطاعات ─────────

def yf_closes(syms):
    import yfinance as yf
    h = yf.download(list(syms), period="1mo", interval="1d", auto_adjust=False, progress=False, threads=False)["Close"]
    return {s: [(t.date().isoformat(), float(v)) for t, v in h[s].dropna().items()] for s in syms if s in h}


def sectors(px):
    sp = px.get("SPY") or []
    if len(sp) < 7:
        return None
    d = sp[-1][0]
    ch = lambda r: (r[-1][1] / r[-6][1] - 1) * 100 if len(r) > 5 and r[-1][0] == d else None
    base, got = ch(sp), []
    for s, (n, k) in SECT.items():
        v = ch(px.get(s) or [])
        if v is not None:
            got.append((v - base, v, n, k))
    if len(got) < 9:
        return None
    got.sort(reverse=True)
    up, top, low = sum(v > 0 for _, v, _, _ in got), got[:3], got[-2:]
    t = sum(k for *_, k in top)
    r = "القيادة لقطاعات المخاطرة" if t >= 2 else "القيادة للقطاعات الدفاعية، وهذا حذر" if t <= -2 else "القيادة مختلطة"
    if top[1][1] < 0:
        r = r.replace("القيادة لقطاعات المخاطرة", "قطاعات المخاطرة أقل نزولاً").replace("القيادة للقطاعات الدفاعية، وهذا حذر", "القطاعات الدفاعية أقل نزولاً، وهذا حذر")
    r += f". ارتفع {up} من {len(got)} قطاعاً" + ("، والمشاركة واسعة" if up >= 8 else "، والمشاركة ضيقة" if up <= 4 else "")
    if base > 0 and up <= 4:
        r += ". المؤشر صاعد وأكثر القطاعات نازلة: خلاف يُذكر"
    row = lambda x: {"n": x[2], "v": I._p(x[1]), "t": 1 if x[1] > .3 else -1 if x[1] < -.3 else 0}
    return {"key": "sect", "title": "قيادة القطاعات", "when": f"{int(d[8:])}/{int(d[5:7])}، التغيّر خلال 5 أيام", "rows": [row(x) for x in top + low], "read": r + "."}


# ───────── تطرّف COT ─────────

def cot_hist(now, get=None):
    """صافي المراكز نسبةً للفائدة المفتوحة من ملفات CFTC السنوية (الصيغة الموحّدة نفسها)، قراءة واحدة في الأسبوع."""
    get = get or (lambda u: backup._get(u, 60))
    out = {}
    for y in range(now.year - 3, now.year + 1):
        try:
            z = zipfile.ZipFile(io.BytesIO(get(f"https://www.cftc.gov/files/dea/history/com_fin_txt_{y}.zip")))
            for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="latin-1")):
                if len(r) > 40 and r[cot.I_CODE].strip() == cot.ES_CODE:
                    oi = cot._int(r[cot.I_OI])
                    out[cot._date(r)] = [round((cot._int(r[a]) - cot._int(r[b])) / oi * 100, 2) for a, b in ((cot.I_LEV_L, cot.I_LEV_S), (cot.I_AM_L, cot.I_AM_S))]
        except Exception as e:  # noqa: BLE001
            print("تاريخ COT:", y, type(e).__name__)
    return out


def cot_extreme(hist, last, now):
    """موضع آخر قراءة بين آخر ~156 أسبوعاً. أدنى أو أعلى عُشر = تطرّف."""
    if not last or not last.get("oi"):
        return None
    wk = {}
    for d, v in sorted({**hist, last["date"]: [round((last["lev_long"] - last["lev_short"]) / last["oi"] * 100, 2), round((last["am_long"] - last["am_short"]) / last["oi"] * 100, 2)]}.items()):
        wk[date.fromisoformat(d).isocalendar()[:2]] = v
    rows = list(wk.values())[-156:]
    if len(rows) < 100:
        return None
    pc = [sum(r[i] <= rows[-1][i] for r in rows) / len(rows) for i in (0, 1)]
    nm = ("الصناديق السريعة", "مديرو الأصول")
    st = [-1 if p <= .1 else 1 if p >= .9 else 0 for p in pc]
    w = lambda p: "تطرّف بيع" if p <= .1 else "تطرّف شراء" if p >= .9 else "ضمن المعتاد"
    r = "، و".join(f"{nm[i]} عند {'أقصى بيع' if st[i] < 0 else 'أقصى شراء'}" for i in (0, 1) if st[i])
    r = (r + ": ازدحام محتمل، وهو تحذير لا إشارة دخول" if r else "لا تطرّف: المراكز ضمن المعتاد خلال ثلاث سنوات")
    tf = c.third_friday(now.year, now.month)
    if now.month % 3 == 0 and abs((now.date() - tf).days) <= 7:
        r += ". هذا أسبوع انتقال العقود، فقد تقفز المراكز بلا تغيّر في الرأي"
    return {"key": "cotx", "title": "تمركز الصناديق مقابل تاريخه", "when": f"{int(last['date'][8:])}/{int(last['date'][5:7])}، بين آخر {len(rows)} أسبوعاً",
            "rows": [{"n": nm[i], "v": f"{w(pc[i])} (فوق {pc[i] * 100:.0f}% من تاريخه)", "t": 0} for i in (0, 1)], "read": r + "."}


# ───────── الأرقام ─────────

def cause(d):
    """طلب أم عرض؟ قواعد تقديرية: دليلا الطلب استهلاك حقيقي وأجور، ودليلا العرض طاقة وغذاء."""
    a3 = lambda k: None if I.at(d.get(k)) is None or I.at(d.get(k), 3) is None else ((I.at(d[k]) / I.at(d[k], 3)) ** 4 - 1) * 100
    pce, wage, en, fd, core = a3("rpce"), I.yy(d.get("wage")), a3("energy"), a3("food"), I.yy(d.get("core"))
    if None in (pce, wage, en, fd, core):
        return None
    dem, sup = (pce >= 2.5) + (wage >= 3.8), (en >= 8) + (fd >= 4)
    weak = pce < 1.5
    k, t = ("dem", "أقرب إلى الطلب: رفع الفائدة يعالجه") if dem > sup else ("sup", "أقرب إلى نقص العرض: رفع الفائدة يضعف النمو ولا ينتج نفطاً ولا غذاءً") if sup > dem else ("mix", "طلب وعرض معاً") if dem else ("calm", "لا ضغط واضحاً من الطلب ولا من العرض")
    if k == "sup" and weak:
        t += "، والاستهلاك ضعيف أصلاً"
    return {"key": "cause", "title": "سبب التضخم: طلب أم عرض؟", "when": I.mon(d["rpce"]) + "، آخر 3 أشهر بمعدل سنوي",
            "rows": [{"n": "الاستهلاك الحقيقي", "v": I._p(pce), "t": 1 if pce >= 2.5 else -1 if weak else 0}, {"n": "الأجور عن سنة", "v": I._p(wage), "t": 0},
                     {"n": "الطاقة", "v": I._p(en), "t": -1 if en >= 8 else 1 if en < 0 else 0}, {"n": "الغذاء", "v": I._p(fd), "t": -1 if fd >= 4 else 0}, {"n": "التضخم الأساسي عن سنة", "v": I._p(core), "t": 0}], "read": t + ". تقدير بالقواعد."}


def qavg(rows):
    """متوسط أشهر الربع الجاري المنشورة مقابل متوسط الربع السابق كاملاً."""
    if not rows:
        return None
    r = date.fromisoformat(rows[-1][0])
    k = (r.month - 1) % 3
    cur, old = [I.at(rows, i) for i in range(k + 1)], [I.at(rows, k + 1 + i) for i in range(3)]
    return None if None in cur + old else ((sum(cur) / len(cur)) / (sum(old) / 3) - 1) * 100


def control(d):
    ks = ("rs_a", "rs_g", "rs_b", "rs_f")
    m = [dict(d.get(k) or []) for k in ks]
    return [(x, v - sum(y[x] for y in m)) for x, v in d.get("rs") or [] if all(x in y for y in m)]


def rebound(m, q):
    if m is None or q is None:
        return ""
    return "الشهر ارتد لكن الربع نازل: ارتداد لا نمو" if m > 0 and q <= 0 else "الشهر ضعيف والربع ما زال صاعداً" if m <= 0 < q else "الشهر والربع في الاتجاه نفسه"


def industry(d):
    t, m, u, q = I.mm(d.get("ip")), I.mm(d.get("ipm")), I.mm(d.get("ipu")), qavg(d.get("ipm"))
    if None in (t, m, u):
        return None
    r = "المصانع أقوى من العنوان: الضعف من الكهرباء والغاز أو المناجم" if m - t >= .15 else "المصانع أضعف من العنوان: القوة من الكهرباء والغاز أو المناجم" if t - m >= .15 else "المصانع والعنوان متقاربان"
    r += ". " + rebound(m, q) if q is not None else ""
    f = lambda v: 1 if v >= .2 else -1 if v <= -.2 else 0
    return {"key": "ind", "title": "الإنتاج الصناعي", "when": I.mon(d["ip"]), "rows": [{"n": n, "v": I._p(v), "t": f(v)} for n, v in (("الرقم العام", t), ("المصانع وحدها", m), ("الكهرباء والغاز", u), ("المصانع: متوسط الربع", q)) if v is not None], "read": r + "."}


def vintage(sid, day, key, start):
    """السلسلة كما كانت منشورة في ذلك اليوم (ALFRED)."""
    q = urllib.parse.urlencode({"series_id": sid, "api_key": key, "file_type": "json", "realtime_start": day, "realtime_end": day, "observation_start": start})
    return [(o["date"], float(o["value"])) for o in json.loads(backup._get("https://api.stlouisfed.org/fred/series/observations?" + q).decode("utf-8"))["observations"] if o["value"] != "."]


def revisions(rows, old):
    """تعديل وظائف الشهرين السابقين: التغيّر المنشور الآن ناقص المنشور قبل التقرير الأخير."""
    out = []
    for n in (1, 2):
        m = I._back(date.fromisoformat(rows[-1][0]), n)
        k = lambda r: None if I.at(r, 0, m) is None or I.at(r, 1, m) is None else I.at(r, 0, m) - I.at(r, 1, m)
        a, b = k(rows), k(old)
        if a is None or b is None:
            return None
        out.append((I.MONTHS[m.month - 1], a - b))
    return out


def policy(d, dots=None):
    f, n = d.get("ffu") or [], d.get("nfci") or []
    m = [dict(d.get(k) or []) for k in ("walcl", "tga", "rrp")]
    ws = sorted(set(m[0]) & set(m[1]) & set(m[2]))
    if len(f) < 130 or len(n) < 6 or len(ws) < 5:
        return None
    net = [m[0][w] / 1e3 - m[1][w] / 1e3 - m[2][w] for w in (ws[-5], ws[-1])]
    lq, pol, cd = (net[1] / net[0] - 1) * 100, f[-1][1] - f[-130][1], n[-1][1] - n[-5][1]
    s = [-1 if pol > .1 else 1 if pol < -.1 else 0, 1 if lq >= 1.5 else -1 if lq <= -1.5 else 0, -1 if cd >= .05 else 1 if cd <= -.05 else 0]
    r = "الثلاثة تدفع باتجاه واحد" if abs(sum(s)) == 3 else "القوى متعارضة: " if 1 in s and -1 in s else "لا قوة واضحة" if not any(s) else ""
    w = lambda x, a, b, z: a if x > 0 else b if x < 0 else z
    det = "، و".join((w(s[0], "السياسة تيسّر", "السياسة تشدد", "السياسة ثابتة"), w(s[1], "السيولة تزيد", "السيولة تنقص", "السيولة شبه ثابتة"), w(s[2], "الظروف المالية تتيسّر", "الظروف المالية تضيق", "الظروف المالية لم تتغيّر")))
    r = r + det if r.endswith(": ") else f"{r}: {det}" if r else det
    rows = [{"n": "الفائدة خلال 6 أشهر", "v": f"{pol:+.2f} (الآن {f[-1][1]:.2f}%)", "t": s[0]}, {"n": "السيولة الصافية 4 أسابيع", "v": I._p(lq), "t": s[1]}, {"n": "الظروف المالية 4 أسابيع", "v": f"{cd:+.2f}", "t": s[2]}]
    for y, a, b in dots or []:
        rows.append({"n": f"توقع الأعضاء لنهاية {y}", "v": f"{b:.1f}% (كان {a:.1f}%)", "t": -1 if b > a else 1 if b < a else 0})
    if dots:
        up = [b - a for _, a, b in dots]
        r += ". الأعضاء " + ("رفعوا توقعاتهم للفائدة" if min(up) >= 0 and sum(up) > 0 else "خفضوا توقعاتهم للفائدة" if max(up) <= 0 and sum(up) < 0 else "لم يغيّروا توقعاتهم" if not any(up) else "عدّلوا توقعاتهم في اتجاهين")
    return {"key": "net", "title": "الفدرالي والسيولة والظروف المالية", "when": f"{int(ws[-1][8:])}/{int(ws[-1][5:7])}", "rows": rows, "read": r + "."}


# ───────── أيام تسحب السيولة ─────────

def _roll(d):
    while d.weekday() > 4 or d.isoformat() in c.HOLIDAYS:
        d += timedelta(days=1)
    return d


def drains(a, z):
    """ضرائب ربع سنوية (IRS: 15 من الأول والرابع والسادس والتاسع، والشركات في الثاني عشر) وتسوية سندات الخزانة (منتصف الشهر وآخره)، مع ترحيل العطل."""
    out, y, m = [], a.year, a.month
    while date(y, m, 1) <= z:
        end = date(y + m // 12, m % 12 + 1, 1) - timedelta(days=1)
        mid = _roll(date(y, m, 15))
        out.append([mid.isoformat(), "ضرائب وتسوية سندات: سحب سيولة" if m in (1, 4, 6, 9, 12) else "تسوية سندات: سحب سيولة", 3])
        out.append([_roll(end).isoformat(), "تسوية سندات: سحب سيولة", 3])
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return [x for x in out if a.isoformat() <= x[0] <= z.isoformat()]


# ───────── درس اليوم (92) ─────────

def why(state, day, chg):
    """أكثر محرّك تحرّك ذلك اليوم قياساً بتذبذبه ووافق اتجاه ES: «السبب الأرجح» لا المؤكد."""
    best = None
    for k, n, pol in (("y10", "العوائد", -1), ("dxy", "الدولار", -1), ("oil", "النفط", -1), ("vix", "الخوف (VIX)", -1), ("hyg", "الائتمان", 1), ("nq", "التكنولوجيا", 1)):
        r = backup.recall(state, k)
        i = next((j for j, x in enumerate(r) if x[0] == day), None)
        if i is None or i < 15:
            continue
        df = [(r[j][1] - r[j - 1][1]) / (1 if k == "y10" else r[j - 1][1]) for j in range(i - 14, i + 1)]
        sd = statistics.pstdev(df[:-1])
        if not sd:
            continue
        zz = df[-1] / sd
        if zz * pol * chg > 0 and abs(zz) >= 1 and k not in ("vix", "nq") and (best is None or abs(zz) > best[0]):
            best = (abs(zz), f"{n} {'صعدت' if zz > 0 else 'نزلت'}" if n == "العوائد" else f"{n} {'تحسّن' if zz > 0 else 'تدهور'}" if k == "hyg" else f"{n} {'صعد' if zz > 0 else 'نزل'}", k)
    return (best[1], best[2]) if best else None


def lesson(rs):
    """rs: [(نتيجة العامل الأول، اسمه، سبب اليوم أو None)] لأيام الأسبوع المحسومة."""
    bad = [x for x in rs if x[0] == "wrong"]
    if not rs:
        return ""
    if not bad:
        return "العامل الأول صمد طوال الأسبوع: أبقه مرشّحك الأول حتى يتغير الدليل."
    w = [x[2][0] for x in bad if x[2]]
    if w:
        k = max(set(w), key=w.count)
        return f"حين أخطأ العامل الأول كان السبب الأرجح: {k}. راقب هذا قبل أن تعتمد العامل الأول وحده."
    return "أخطأ العامل الأول بلا محرّك واضح بديل: في مثل هذه الأيام خفّض الثقة وانتظر تأكيد السوق."


# ───────── الجمع ─────────

def extend(base, d, extra):
    """يضيف السطور إلى أقسام inside الموجودة بلا تكرار أقسام."""
    by = {s["key"]: dict(s, rows=list(s["rows"])) for s in base}
    if "infl" in by and I.mm(d.get("sup")) is not None:
        v = I.mm(d["sup"])
        i = next((j for j, r in enumerate(by["infl"]["rows"]) if r["n"] == "السلع الأساسية"), len(by["infl"]["rows"]))
        by["infl"]["rows"].insert(i, {"n": "الخدمات بلا سكن", "v": I._p(v), "t": -1 if v >= .25 else 1 if v < 0 else 0})
    rv = extra.get("rev")
    if "jobs" in by and rv:
        tot = sum(x for _, x in rv)
        by["jobs"]["rows"] += [{"n": f"مراجعة {m}", "v": f"{x:+.0f} ألف", "t": 1 if x > 0 else -1 if x < 0 else 0} for m, x in rv]
        by["jobs"]["read"] += f" مراجعة الشهرين السابقين {tot:+.0f} ألف" + ("، وهي تغيّر الصورة أكثر من الرقم الجديد." if abs(tot) >= 50 else ".")
    ct = control(d)
    q = qavg(ct)
    if "retail" in by and q is not None:
        by["retail"]["rows"].insert(3, {"n": "الضابطة: متوسط الربع", "v": I._p(q), "t": 1 if q >= .5 else -1 if q < 0 else 0})
        by["retail"]["read"] += " " + rebound(I.mm(ct), q) + "."
    order = [extra.get("sect"), extra.get("net")] + [by.get(k) for k in ("yields", "credit", "res")] + [extra.get("cotx"), by.get("infl"), extra.get("cause"), by.get("jobs"), by.get("gdp"), by.get("retail"), extra.get("ind"), by.get("house"), by.get("trade")]
    return [s for s in order if s]


def safe(name, fn):
    try:
        return fn()
    except Exception as e:  # noqa: BLE001
        print(f"تفاصيل الكتاب: تعذّر {name}: {type(e).__name__} {str(e)[:80]}")
        return None


def get(state, now, base, fetch, closes=yf_closes, key=None):
    """القطاعات كل ساعتين، والبقية كل 12 ساعة، وتاريخ COT مرة في الأسبوع. فشل جزء لا يُسقط غيره."""
    key = key or os.environ.get("FRED_API_KEY", "")
    b = state.setdefault("deep", {})
    old = lambda k, h: not b.get(k + "_at") or now - datetime.fromisoformat(b[k + "_at"]) > timedelta(hours=h)
    if old("sect", 2):
        v = safe("القطاعات", lambda: sectors(closes(["SPY"] + list(SECT))))
        if v or old("sect", 48):
            b.update(sect=v, sect_at=now.isoformat())
    if old("coth", 24 * 6):
        h = safe("تاريخ COT", lambda: cot_hist(now))
        if h and len(h) > 100:
            b.update(coth=h, coth_at=now.isoformat())
    if old("num", I.TTL_H):
        d = safe("الأرقام", lambda: fetch(now, 800, SERIES)[0]) or {}
        if len(d) >= len(SERIES) - 4:
            x = {"cause": safe("سبب التضخم", lambda: cause(d)), "ind": safe("الصناعة", lambda: industry(d))}

            def rev():
                rel = json.loads(backup._get("https://api.stlouisfed.org/fred/series/vintagedates?" + urllib.parse.urlencode({"series_id": "PAYEMS", "api_key": key, "file_type": "json", "sort_order": "desc", "limit": 1})).decode("utf-8"))["vintage_dates"][0]
                return revisions(d["nfp"], vintage("PAYEMS", (date.fromisoformat(rel) - timedelta(days=1)).isoformat(), key, I._back(now.date(), 8).isoformat()))

            def dots():
                vs = json.loads(backup._get("https://api.stlouisfed.org/fred/series/vintagedates?" + urllib.parse.urlencode({"series_id": "FEDTARMD", "api_key": key, "file_type": "json", "sort_order": "desc", "limit": 2})).decode("utf-8"))["vintage_dates"]
                a, z = (dict(vintage("FEDTARMD", v, key, f"{now.year}-01-01")) for v in (vs[1], vs[0]))
                return [(int(k[:4]), a[k], z[k]) for k in sorted(z) if k in a][:2]
            x["net"] = safe("السياسة والسيولة", lambda: policy(d, safe("توقعات الأعضاء", dots)))
            x["rev"] = safe("المراجعات", rev)
            b.update(num={"x": x, "d": {k: d[k][-16:] for k in ("sup", "rs", "rs_a", "rs_g", "rs_b", "rs_f") if d.get(k)}}, num_at=now.isoformat())
    n = b.get("num") or {"x": {}, "d": {}}
    return extend(base, n["d"], {**n["x"], "sect": b.get("sect"), "cotx": safe("تطرّف COT", lambda: cot_extreme(b.get("coth") or {}, state.get("cot_last"), now))})
