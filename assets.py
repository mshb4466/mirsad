# -*- coding: utf-8 -*-
"""
مِرصاد — الأصول المتعددة (تجريبي): الذهب، النفط، NQ، البيتكوين، واليورو مقابل الدولار والين والجنيه والنيوزيلندي.

- مستقل عن محرك ES: لا يغيّر أي حساب فيه، وفشله لا يؤثر على تقريره. يعمل بعد runner.py ويكتب docs/assets.json.
- لكل أصل ملف تعريف: عوامله وأوزانه وإشارة كل عامل، أحداثه، أخباره، COT، والجاما إن توفرت.
- الإشارة في [-1,+1]: موجب = داعم لسعر الأصل نفسه (للأزواج: صعود الزوج)، سالب = ضاغط.
- منهج الكتاب (الجزء الرابع، نسخة ديسمبر 2026: الفصول 58-68 و75-79 و90-91): الوزن يتبع المحرّك الحالي، والسبب قبل الاتجاه، والعلاقة الضعيفة أو المتقلبة يخف
  وزنها، والحدث الجيوسياسي لا يُحسب بلا قناة انتقال وتأكيد، وكل قراءة لها سيناريو أساسي وبديل وتأكيد وإبطال. الماكرو لا يعطي أمر شراء أو بيع.
- الأوزان وحدود التطبيع **أحكام تقديرية غير معايَرة**، ولم تُختبر تاريخياً. السجل اليومي في assets_history.csv لقياسها لاحقاً.
- مصدر ناقص = العامل يسقط ويُذكر اسمه؛ لا يُخترع رقم. تحت الحد الأدنى للتغطية: «غير متاح».

التشغيل:  python assets.py            يكتب docs/assets.json
          python assets.py --report   ملخص سجل الأداء لكل أصل
"""
import argparse
import csv
import io
import itertools
import json
import math
import os
import re
import statistics
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone

import collector as c
import cot as cot_mod
import dashboard
import earnings
import events_ctx
import indicators
import gamma as gm
import geo as geo_mod
import holidays
import macro
import runner
import values

STATE = "assets_state.json"
HISTORY = "assets_history.csv"
HIST_COLS = ["date", "asset", "score", "key", "close"]
MIN_COVERAGE = 0.5
LABEL_T = 0.25
N = 20                       # نافذة التغيّر بأيام التداول
MAX_AGE_D = 7                # أقدم رصد مقبول لسلسلة يومية
UA = {"User-Agent": "Mozilla/5.0 (mirsad-assets)"}

SYMBOLS = {
    "nq": "NQ=F", "gold": "GC=F", "oil": "CL=F", "btc": "BTC-USD",
    "eurusd": "EURUSD=X", "eurjpy": "EURJPY=X", "eurgbp": "EURGBP=X", "eurnzd": "EURNZD=X",
    "es": "ES=F", "dxy": "DX-Y.NYB", "y10": "^TNX", "vix": "^VIX", "copper": "HG=F", "hsi": "^HSI", "dax": "^GDAXI", "soxx": "SOXX", "ttf": "TTF=F",
}

# مفتاح العامل: (الاسم، السلسلة، النوع pct/bp/level، المقياس الذي يساوي إشارة كاملة، وصف الوحدة)
FACTORS = {
    "fed": "ميل الفدرالي من البيانات", "gap": "تسعير السوق للفائدة مقابل البيانات", "real": "العائد الحقيقي الأمريكي 10 سنوات",
    "y10": "العائد الأمريكي 10 سنوات", "dxy": "الدولار", "bei": "توقعات التضخم 10 سنوات", "credit": "فروق الائتمان",
    "liq": "السيولة الصافية", "vix": "الخوف في السوق (VIX)", "es": "شهية المخاطرة (S&P 500)", "nq": "شهية المخاطرة (ناسداك)",
    "copper": "النحاس (الطلب الصناعي)", "hsi": "أسهم هونغ كونغ (الطلب الصيني)", "soxx": "أسهم الرقائق", "dax_es": "الأسهم الأوروبية مقابل الأمريكية",
    "geo": "التوترات الجيوسياسية", "stocks": "مخزونات النفط الأمريكية", "curve": "منحنى عقود النفط", "funding": "تمويل العقود الدائمة",
    "d_us": "فرق العائد: اليورو − أمريكا (سنتان)", "d_jp": "فرق العائد: اليورو − اليابان (10 سنوات)", "d_uk": "فرق العائد: اليورو − بريطانيا (5 سنوات)",
    "d_nz": "فرق العائد: اليورو − نيوزيلندا", "mom": "زخم السعر نفسه", "energy": "كلفة الطاقة على أوروبا (نفط وغاز)",
    "ez_risk": "علاوة مخاطر ديون منطقة اليورو", "gilt": "علاوة مخاطر السندات البريطانية الطويلة",
}

# w: {عامل: (الوزن، قطبية ارتفاعه على الأصل)}. مجموع الأوزان = 1 لكل أصل.
ASSETS = {
    "nq": {"name": "ناسداك NQ", "unit": "عقد NQ", "dec": 2, "ccy": ("USD",),
           "w": {"fed": (.20, -1), "real": (.20, -1), "credit": (.15, -1), "soxx": (.15, 1), "gap": (.10, -1), "liq": (.10, 1), "vix": (.05, -1), "dxy": (.05, -1)},
           "cot": ("fin", "209742", "NASDAQ"), "etf": "QQQ", "hawk": {"infl": -1, "labor": -1, "growth": 0}, "gaps": ["توجيهات أرباح الشركات الكبرى وإنفاقها على الذكاء الاصطناعي (عناوين فقط)", "اتساع المشاركة داخل ناسداك"]},
    "gold": {"name": "الذهب", "unit": "الذهب", "dec": 1, "ccy": ("USD",),
             "w": {"real": (.26, -1), "dxy": (.21, -1), "geo": (.15, 1), "mom": (.15, 1), "fed": (.12, -1), "bei": (.04, 1), "gap": (.04, -1), "vix": (.03, 1)},
             "cot": ("dis", "088691", "GOLD"), "etf": "GLD", "hawk": {"infl": -1, "labor": -1, "growth": -1}, "gaps": ["مشتريات البنوك المركزية (ربع سنوية ومتأخرة)", "تدفقات صناديق الذهب", "الطلب الصيني والهندي وقيود الاستيراد"]},
    "oil": {"name": "النفط WTI", "unit": "خام WTI", "dec": 2, "ccy": ("USD",),
            "w": {"stocks": (.20, -1), "curve": (.20, 1), "geo": (.20, 1), "copper": (.15, 1), "es": (.15, 1), "dxy": (.10, -1)},
            "cot": ("dis", "067651", "WTI"), "etf": "USO", "hawk": {"infl": 0, "labor": 1, "growth": 1}, "gaps": ["حصص أوبك+ الفعلية (تصل كعناوين أخبار فقط)", "الطاقة الإنتاجية الفائضة لأوبك (شهرية)", "إنتاج الدول خارج أوبك"]},
    "btc": {"name": "البيتكوين", "unit": "البيتكوين", "dec": 0, "ccy": ("USD",),
            "w": {"nq": (.25, 1), "liq": (.20, 1), "dxy": (.15, -1), "real": (.15, -1), "credit": (.10, -1), "funding": (.10, -1), "vix": (.05, -1)},
            "cot": ("fin", "133741", "BITCOIN"), "etf": "DERIBIT", "hawk": {"infl": -1, "labor": -1, "growth": 0}, "gaps": ["تدفقات صناديق ETF (لا واجهة رسمية مجانية)", "المعروض النقدي العالمي M2 (شهري ومتأخر)", "بيانات سلسلة الكتل"]},
    "eurusd": {"name": "يورو/دولار", "unit": "زوج يورو/دولار", "dec": 4, "ccy": ("EUR", "USD"),
               "w": {"d_us": (.35, 1), "fed": (.15, -1), "energy": (.12, -1), "gap": (.10, -1), "ez_risk": (.08, -1), "vix": (.08, -1), "dax_es": (.06, 1), "es": (.06, 1)},
               "cot": ("fin", "099741", "EURO FX"), "etf": "FXE", "hawk": {"infl": -1, "labor": -1, "growth": -1}, "gaps": []},
    "eurjpy": {"name": "يورو/ين", "unit": "زوج يورو/ين", "dec": 2, "ccy": ("EUR", "JPY"),
               "w": {"d_jp": (.38, 1), "es": (.22, 1), "y10": (.18, 1), "vix": (.14, -1), "ez_risk": (.08, -1)},
               "cot": ("fin", "099741", "EURO FX"), "cot_minus": ("fin", "097741", "YEN"), "gaps": ["توقيت تدخل اليابان في سوق الصرف", "تدفقات المؤسسات اليابانية إلى الخارج"]},
    "eurgbp": {"name": "يورو/باوند", "unit": "زوج يورو/باوند", "dec": 4, "ccy": ("EUR", "GBP"),
               "w": {"d_uk": (.45, 1), "vix": (.18, 1), "gilt": (.15, 1), "es": (.14, -1), "ez_risk": (.08, -1)},
               "cot": ("fin", "099741", "EURO FX"), "cot_minus": ("fin", "096742", "BRITISH POUND"), "gaps": ["المخاطر السياسية والمالية البريطانية قبل الموازنة", "صفقات الاستحواذ الكبيرة"]},
    "eurnzd": {"name": "يورو/نيوزيلندي", "unit": "زوج يورو/نيوزيلندي", "dec": 4, "ccy": ("EUR", "NZD"),
               "w": {"d_nz": (.32, 1), "es": (.23, -1), "vix": (.15, 1), "copper": (.14, -1), "hsi": (.10, -1), "ez_risk": (.06, -1)},
               "cot": ("fin", "099741", "EURO FX"), "cot_minus": ("fin", "112741", "DOLLAR"), "gaps": ["عوائد نيوزيلندا اليومية (لا مصدر مجاني موثوق)", "أسعار الحليب المجفف (مزاد GDT مرتين شهرياً، يظهر موعده فقط)"]},
}
NO_GAMMA = "لا سوق خيارات بمصدر مجاني لهذا الزوج، فلا تُعرض مستويات جاما."

_E = ("central", "البنك المركزي الأوروبي", '(ECB OR Lagarde OR "euro zone") (rates OR inflation OR euro) when:7d', 4)
NEWS = {
    "nq": [("main", "ناسداك والتقنية", '(Nasdaq OR "tech stocks" OR semiconductors OR Nvidia) when:7d', 5), ("fed", "الفدرالي", '(Fed OR FOMC) (rate OR inflation) when:7d', 4)],
    "gold": [("main", "الذهب", '("gold prices" OR bullion OR "spot gold") when:7d', 5), ("cb", "مشتريات البنوك المركزية", '"central bank" gold (reserves OR buying) when:7d', 3)],
    "oil": [("main", "النفط", '("oil prices" OR crude OR Brent OR WTI) when:7d', 5), ("opec", "أوبك والإمدادات", '(OPEC OR "crude inventories" OR Hormuz) when:7d', 4)],
    "btc": [("main", "البيتكوين", '(Bitcoin OR BTC) (price OR ETF OR regulation) when:7d', 5), ("etf", "صناديق البيتكوين", '"bitcoin ETF" (inflows OR outflows) when:7d', 3)],
    "eurusd": [("main", "اليورو والدولار", '("EUR/USD" OR "euro dollar" OR "dollar index" OR "euro falls" OR "euro rises") when:7d', 4), _E],
    "eurjpy": [("main", "الين وبنك اليابان", '(yen OR "Bank of Japan" OR BOJ) (rate OR intervention OR currency) when:7d', 5), _E],
    "eurgbp": [("main", "الباوند وبنك إنكلترا", '("Bank of England" OR "pound sterling" OR "British pound" OR "GBP/USD" OR "EUR/GBP" OR "UK inflation") when:7d', 5), _E],
    "eurnzd": [("main", "النيوزيلندي وبنكه المركزي", '(RBNZ OR "New Zealand dollar" OR "NZD/USD" OR "kiwi dollar" OR "New Zealand economy" OR "dairy auction") when:7d', 5), _E],
}


def clip(x, lo=-1.0, hi=1.0):
    return max(lo, min(hi, x))


def ltr(s):
    """يعزل الأرقام بإشارتها ونسبتها حتى لا ينقلب ترتيبها داخل النص العربي."""
    return re.sub(r"[+-]?\d[\d.,]*%?", lambda m: "\u2066" + m.group(0) + "\u2069", s)


# ───────────── الجلب (كل مصدر يفشل وحده) ─────────────

def _get(url, timeout=25):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def fetch_prices(now):
    """{مفتاح: [(تاريخ، افتتاح، أعلى، أدنى، إغلاق)]} يومي لسنة."""
    import yfinance as yf
    out, bad = {}, []
    y, m = now.year, now.month
    codes = "FGHJKMNQUVXZ"

    def cl(k):                                       # عقد نفط بعد k شهر (بعيد عن انتهاء العقد القريب)
        i = (m - 1 + k) % 12
        return "CL%s%02d.NYM" % (codes[i], (y + (m - 1 + k) // 12) % 100)
    for key, sym in {**SYMBOLS, "cl_near": cl(2), "cl_far": cl(5)}.items():
        try:
            for a in range(3):
                try:
                    h = yf.Ticker(sym).history(period="1y", interval="1d", auto_adjust=False).dropna(subset=["Close"])
                    break
                except Exception as e:  # noqa: BLE001
                    if a == 2 or not any(w in str(e).lower() for w in ("too many", "rate limit", "429")):
                        raise
                    time.sleep(4 * (a + 1))
            rows = [(i.date().isoformat(), float(r["Open"]), float(r["High"]), float(r["Low"]), float(r["Close"])) for i, r in h.iterrows()]
            if not rows:
                raise ValueError("لا بيانات")
            if key == "y10" and rows[-1][4] > 20:
                rows = [(d, *(v / 10 for v in x)) for d, *x in rows]
            out[key] = rows
            time.sleep(0.1)
        except Exception as e:  # noqa: BLE001
            bad.append(f"{key}: {type(e).__name__}")
    return out, bad


def fetch_hourly(now):
    """{مفتاح: {وقت UTC: إغلاق}} شموع 60 دقيقة لعشرة أيام، لقياس العلاقة الحالية ورد الفعل على الإصدارات."""
    import yfinance as yf
    out = {}
    for key in list(ASSETS) + sorted(MARKET - set(ASSETS)):
        try:
            h = yf.Ticker(SYMBOLS[key]).history(period="10d", interval="60m", auto_adjust=False)["Close"].dropna()
            out[key] = {i.to_pydatetime().astimezone(timezone.utc).replace(minute=0, second=0).isoformat(): float(v) for i, v in h.items()}
        except Exception:  # noqa: BLE001
            continue
        time.sleep(0.1)
    if not out:
        raise ValueError("لا بيانات ساعية")
    return out


def parse_ecb(text):
    return sorted((r["TIME_PERIOD"], float(r["OBS_VALUE"])) for r in csv.DictReader(io.StringIO(text)) if r.get("OBS_VALUE"))


def parse_mof(text):
    """ملف وزارة المالية اليابانية: عمود Date ثم 1Y 2Y ... 10Y."""
    rows = list(csv.reader(io.StringIO(text)))
    hi = next(i for i, r in enumerate(rows) if r and r[0].strip().lower() == "date")
    col = [x.strip().upper() for x in rows[hi]].index("10Y")
    out = []
    for r in rows[hi + 1:]:
        try:
            out.append((datetime.strptime(r[0].strip(), "%Y/%m/%d").date().isoformat(), float(r[col])))
        except (ValueError, IndexError):
            continue
    return sorted(out)


def parse_boe(text):
    out = []
    for r in csv.reader(io.StringIO(text)):
        try:
            out.append((datetime.strptime(r[0].strip(), "%d %b %Y").date().isoformat(), float(r[1])))
        except (ValueError, IndexError):
            continue
    return sorted(out)


def _ecb(tenor, curve="A"):
    """curve: A = دول AAA، وC = كل دول منطقة اليورو."""
    return parse_ecb(_get("https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_%s.SV_C_YM.SR_%s?lastNObservations=60&format=csvdata" % (curve, tenor)).decode("utf-8"))


def _mof():
    base = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/"
    rows = {}
    for p in ("historical/jgbcme_all.csv", "jgbcme.csv"):
        rows.update(parse_mof(_get(base + p, 40).decode("utf-8", "replace")))
    return sorted(rows.items())[-90:]


def _boe(now, code="IUDSNPY"):
    q = {"csv.x": "yes", "Datefrom": (now - timedelta(days=100)).strftime("%d/%b/%Y"), "Dateto": "now", "SeriesCodes": code,
         "CSVF": "TN", "UsingCodes": "Y", "VPD": "Y", "VFD": "N"}
    return parse_boe(_get("https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?" + urllib.parse.urlencode(q)).decode("utf-8", "replace"))


def _funding(now):
    q = urllib.parse.urlencode({"instrument_name": "BTC-PERPETUAL", "start_timestamp": int((now - timedelta(days=7)).timestamp() * 1000), "end_timestamp": int(now.timestamp() * 1000)})
    rows = json.loads(_get("https://www.deribit.com/api/v2/public/get_funding_rate_history?" + q))["result"]
    v = [float(r["interest_8h"]) for r in rows]
    if len(v) < 24:
        raise ValueError("تمويل قليل")
    return sum(v) / len(v)


def _cot_rows():
    return {"fin": _get("https://www.cftc.gov/dea/newcot/FinComWk.txt", 40).decode("utf-8", "replace"),
            "dis": _get("https://www.cftc.gov/dea/newcot/c_disagg.txt", 40).decode("utf-8", "replace")}


def parse_cot(text, kind, code, word):
    """صافي المراكز كنسبة من الفائدة المفتوحة: fast = الصناديق ذات الرافعة (fin) أو الأموال المُدارة (dis)، slow = مديرو الأصول (fin).
    لا تُستعمل أعمدة التغيّر في الملف: صارت منذ 16 ديسمبر 2026 تغيّراً عن التقرير السابق لا عن أسبوع."""
    cols = {"fast": (14, 15), "slow": (11, 12)} if kind == "fin" else {"fast": (13, 14)}
    for r in csv.reader(io.StringIO(text)):
        if len(r) > 32 and r[3].strip() == code:
            if word not in r[0].upper():
                raise ValueError(f"رمز {code} باسم غير متوقع: {r[0].strip()[:40]}")
            oi, out = cot_mod._int(r[7]), {"date": cot_mod._date(r)}
            for k, (a, b) in cols.items():
                a, b = cot_mod._int(r[a]), cot_mod._int(r[b])
                if oi <= 0 or not (0 <= a <= oi and 0 <= b <= oi):
                    raise ValueError("أرقام COT غير منطقية")
                out[k] = (a - b) / oi * 100
            return out
    raise ValueError(f"لا صف COT بالرمز {code}")


OPT = r"^(%s)(\d{6})([CP])(\d{8})$"


def _walls(rows, spot, band):
    up = [r for r in rows if spot <= r["k"] <= spot * (1 + band)]
    dn = [r for r in rows if spot * (1 - band) <= r["k"] <= spot]
    return (max(up, key=lambda r: r["call"])["k"] if up else None, min(dn, key=lambda r: r["put"])["k"] if dn else None)


def exp_ref(now, crypto=False):
    """(أقرب يوم انتهاء لم ينقضِ، اسمه). الصناديق تنتهي 16:00 نيويورك أيام العمل، وDeribit الساعة 08:00 UTC كل يوم."""
    if crypto:
        today = now.astimezone(timezone.utc).date()
        ref = today + timedelta(days=now.astimezone(timezone.utc).hour >= 8)
    else:
        ny = gm.to_ny(now)
        today = ny.date()
        ref = today + timedelta(days=ny.hour >= 16)
        while ref.weekday() >= 5:
            ref += timedelta(days=1)
    d = (ref - today).days
    return ref, "اليوم" if d == 0 else "غداً" if d == 1 else "الجلسة القادمة"


MIN_BUCKET = 12          # سلة أقل من هذا لا تُعرض وحدها (زرها مطفأ)، وتبقى داخل «كل العقود»


def gamma_view(spot, contracts, ts, now, ratio, src, band, note="", min_n=60, crypto=False):
    """ملخص الجاما بوحدة سعر الأصل، لكل العقود معاً ولكل مجموعة سلال استحقاق. ratio: سعر الأصل ÷ سعر صندوقه (1 للبيتكوين)."""
    ref, first = exp_ref(now, crypto)
    contracts = [x for x in contracts if x["oi"] > 0 and gm._exp_date(x["exp"]) >= ref]       # المنتهية لا تُحسب، ولو كانت اللقطة من جلسة سابقة
    if len(contracts) < min_n or not any(x["gamma"] for x in contracts):
        raise ValueError(f"خيارات قليلة ({len(contracts)})")
    span = min(0.24, band * 2)
    fx = lambda v: None if v is None else round(v * ratio, 5)

    def summary(cs):
        rows = gm._rows(spot, cs)
        cw, pw = _walls(rows, spot, band)
        net = sum(r["net"] for r in rows)
        return rows, {"regime": "positive" if net >= 0 else "negative", "net": round(net),
                      "flip": fx(gm.gamma_flip(spot, cs, now, 1 - span, 1 + span)), "call_wall": fx(cw), "put_wall": fx(pw)}
    rows, full = summary(contracts)
    near = [r for r in rows if abs(r["k"] - spot) <= spot * band * 1.5]
    near = sorted(sorted(near, key=lambda r: abs(r["k"] - spot))[:70], key=lambda r: r["k"])        # متصلة حول السعر حتى يُرسم المنحنى
    ks = [r["k"] for r in near]
    groups, nets, info = {b: [] for b in gm.BUCKETS}, {}, {}
    for c in contracts:
        groups[gm.bucket_of(gm._exp_date(c["exp"]), ref)].append(c)
    for b, cs in groups.items():
        by = {r["k"]: r["net"] for r in gm._rows(spot, cs)}
        days = sorted(gm._exp_date(c["exp"]) for c in cs)
        ok = sum(1 for c in cs if c["gamma"]) >= MIN_BUCKET and sum(1 for k in ks if k in by) >= 5
        info[b] = {"ok": ok, "from": days[0].strftime("%d/%m") if days else None, "to": days[-1].strftime("%d/%m") if days else None}
        if ok:
            nets[b] = [round(by[k]) if k in by else None for k in ks]
    use = [b for b in gm.BUCKETS if info[b]["ok"]]
    sets = {"+".join(q): summary([c for b in q for c in groups[b]])[1] for n in range(1, len(use)) for q in itertools.combinations(use, n)}
    return dict({"ok": True, "source": src, "note": note, "at": ts.isoformat(), "fetched": now.isoformat(), "ratio": ratio, "spot": fx(spot),
                 "strikes": [{"k": fx(r["k"]), "net": round(r["net"])} for r in near],
                 "exp": {"first": first, "buckets": info, "net": nets, "sets": sets}}, **full)


def fetch_gamma_etf(key, now):
    etf = ASSETS[key]["etf"]
    raw, _ = gm.fetch("https://cdn.cboe.com/api/global/delayed_quotes/options/%s.json" % etf, tries=2)
    spot, ts, cs = gm.parse_chain(raw, re.compile(OPT % etf))
    pair = gm._pair(SYMBOLS[key], etf)               # نسبة من سعرين في الدقيقة نفسها
    if not pair or not spot:
        raise ValueError("لا سعر متزامن للتحويل")
    band = {"FXE": .03, "USO": .10}.get(etf, .05)
    note = "سيولة خيارات هذا الصندوق ضعيفة؛ المستويات استرشادية." if etf == "FXE" else ""
    return gamma_view(spot, cs, ts, now, pair[1] / pair[2], f"خيارات صندوق {etf} من CBOE (متأخرة نحو 15 دقيقة)، محوّلة إلى سعر الأصل", band, note)


def deribit_contracts(res, now):
    out, spots = [], []
    for r in res:
        m = re.match(r"^BTC-(\d{1,2}[A-Z]{3}\d{2})-(\d+)-([CP])$", r.get("instrument_name", ""))
        iv, u, oi = r.get("mark_iv"), r.get("underlying_price"), r.get("open_interest")
        if not m or not iv or not u or not oi:
            continue
        exp, k, iv = datetime.strptime(m.group(1).title(), "%d%b%y").strftime("%y%m%d"), float(m.group(2)), iv / 100.0
        t = gm._expiry_t(exp, now)
        sv = iv * math.sqrt(t)
        d1 = (math.log(u / k) + sv * sv / 2) / sv
        out.append({"exp": exp, "kind": m.group(3), "k": k, "iv": iv, "oi": oi / 100.0,      # العقد = 1 BTC، ومعادلة GEX تضرب في 100
                    "gamma": math.exp(-d1 * d1 / 2) / (2.5066282746310002 * u * sv)})
        spots.append((t, u))
    if not out:
        raise ValueError("لا عقود")
    return min(spots)[1], out


def fetch_gamma_btc(now):
    res = json.loads(_get("https://www.deribit.com/api/v2/public/get_book_summary_by_currency?currency=BTC&kind=option", 40))["result"]
    spot, cs = deribit_contracts(res, now)
    return gamma_view(spot, cs, now, now, 1.0, "خيارات Deribit", .15, "افتراض اتجاه مراكز صناع السوق أضعف في البيتكوين منه في المؤشرات.", crypto=True)


# ───────────── الحالة والذاكرة ─────────────

def _load(path, d):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return d


def cached(st, key, ttl_min, now, fn, max_age_h=96):
    """قيمة محفوظة إن كانت حديثة، وإلا جلب جديد؛ عند الفشل آخر قيمة ناجحة حتى max_age_h. يسجل حالة المصدر."""
    box = st.setdefault("cache", {})
    e, src = box.get(key), st.setdefault("sources", {})
    age = (now - datetime.fromisoformat(e["at"])).total_seconds() / 60 if e else None
    if age is not None and age < ttl_min:
        return e["v"]
    try:
        v = fn()
        box[key] = {"at": now.isoformat(), "v": v}
        src[key] = {"ok": True, "at": now.isoformat()}
        return v
    except Exception as ex:  # noqa: BLE001
        src[key] = {"ok": False, "at": now.isoformat(), "why": f"{type(ex).__name__}: {str(ex)[:120]}"}
        return e["v"] if age is not None and age < max_age_h * 60 else None


# ───────────── الإشارات ─────────────

def _fresh(rows, now, days=MAX_AGE_D):
    return bool(rows) and (now.date() - date.fromisoformat(rows[-1][0])).days <= days


def _pct(px, k, now):
    r = px.get(k)
    if not _fresh(r, now) or len(r) <= N:
        return None
    return (r[-1][4] / r[-1 - N][4] - 1) * 100


def _at(rows, d):
    v = None
    for a, b in rows:
        if a > d:
            break
        v = b
    return v


def diff_chg(a, b, now, days=28):
    """تغيّر (a − b) بنقاط الأساس خلال days يوماً تقويمياً، على آخر تاريخ مشترك."""
    if not _fresh(a, now, 10) or not _fresh(b, now, 10):
        return None
    end = min(a[-1][0], b[-1][0])
    beg = (date.fromisoformat(end) - timedelta(days=days)).isoformat()
    v = [_at(a, end), _at(b, end), _at(a, beg), _at(b, beg)]
    return None if None in v else ((v[0] - v[1]) - (v[2] - v[3])) * 100


def momentum(rows):
    """زخم السعر نسبةً إلى تقلبه: متوسط إشارتي 20 و60 يوماً."""
    cl = [r[4] for r in rows]
    if len(cl) < 82:
        return None
    sd = statistics.pstdev([cl[i] / cl[i - 1] - 1 for i in range(len(cl) - 60, len(cl))]) or 1e-9
    a, b = (cl[-1] / cl[-1 - n] - 1 for n in (20, 60))
    return clip((a / (sd * math.sqrt(20)) + b / (sd * math.sqrt(60))) / 4), f"{a * 100:+.1f}% خلال 20 يوماً و{b * 100:+.1f}% خلال 60"


def geo_level(view, oil=False):
    """شدة القصة الأعلى غير المهدّئة (0..1). للنفط تُحسب قصص الطاقة أو الشرق الأوسط أو روسيا فقط."""
    best = 0.0
    for g in (view or {}).get("geo") or []:
        if g.get("deesc"):
            continue
        if oil:
            cats = (geo_mod.classify(g.get("title", "")) or {}).get("cats", [])
            if "energy" not in cats and not {"الشرق الأوسط", "روسيا/أوكرانيا"} & set(g.get("regions") or []):
                continue
        best = max(best, clip((float(g.get("severity") or 0) - 1) / 3, 0, 1))
    return best if (view or {}).get("geo_confirmed") else 0.0      # الكتاب 61.2: العنوان وحده لا يكفي


def stocks_surprise(main_state, now):
    """مفاجأة مخزون الخام (فعلي − متوقع، مليون برميل) من آخر رقم موثّق خلال 8 أيام."""
    best = None
    for k, a in ((main_state or {}).get("actuals") or {}).items():
        if not k.startswith("US|oil:crude-oil-inventories") or not str(a.get("status", "")).startswith("verified"):
            continue
        t = datetime.fromisoformat(a["time"])
        x, f = (re.match(r"^\s*(-?[\d.]+)\s*M", str(a.get(q) or "")) for q in ("actual", "forecast"))
        if x and f and timedelta(0) <= now - t <= timedelta(days=8) and (best is None or t > best[0]):
            best = (t, float(x.group(1)) - float(f.group(1)))
    return best[1] if best else None


def raw_signals(px, fred, mac, rates, funding, view, main_state, now):
    """{عامل: (قيمة موجبة = العامل مرتفع، ملاحظة)}. القطبية تُطبَّق لاحقاً بحسب الأصل."""
    s, w = {}, "خلال 20 يوماً"
    mv = macro.analyze(mac, {}, now) if mac else None
    if mv:
        s["fed"] = (clip(mv["lean"]), f"الميل {mv['label']}")
        if mv.get("gap"):
            s["gap"] = (clip(mv["gap"]["value"] / 0.8), mv["gap"]["direction"])
        nl = mv.get("net_liquidity")
        if nl and nl.get("chg_pct") is not None:
            q = nl["chg_pct"]                              # الكتاب 58.4: أقل من نحو 1.5% خلال 4 أسابيع = صغير
            s["liq"] = (0.0 if abs(q) < 1.5 else clip(q / 3), f"{q:+.1f}% خلال 4 أسابيع" + (" (تغيّر صغير)" if abs(q) < 1.5 else ""))
    for k, scale in (("dxy", 3), ("es", 5), ("nq", 6), ("copper", 8), ("hsi", 8), ("soxx", 12)):
        v = _pct(px, k, now)
        if v is not None:
            s[k] = (clip(v / scale), f"{v:+.1f}% {w}")
    a, b = _pct(px, "dax", now), _pct(px, "es", now)
    if a is not None and b is not None:
        s["dax_es"] = (clip((a - b) / 5), f"الفارق {a - b:+.1f}% {w}")
    r = px.get("y10")
    if _fresh(r, now) and len(r) > N:
        y = (r[-1][4] - r[-1 - N][4]) * 100
        s["y10"] = (clip(y / 40), f"{y:+.0f} نقطة أساس {w}")
        be = (mac or {}).get("bei10")
        if _fresh(be, now) and len(be) > N:
            q = (be[-1][1] - be[-1 - N][1]) * 100
            s["bei"] = (clip(q / 25), f"{q:+.0f} نقطة أساس {w}")
            s["real"] = (clip((y - q) / 30), f"{y - q:+.0f} نقطة أساس {w}")
    r = px.get("vix")
    if _fresh(r, now):
        v, hist = r[-1][4], [x[4] for x in r]
        q = sum(x <= v for x in hist) / len(hist)          # نسبةً إلى سنته: الكتاب لا يعتمد حداً رقمياً عاماً (60.1)
        s["vix"] = (clip((q - .5) * 2), f"{v:.1f}، أعلى من {q:.0%} من قراءات سنته")
    oas = (fred or {}).get("hy_oas")
    if _fresh(oas, now, 10) and len(oas) >= 60:
        lvl, hist = oas[-1][1], [v for _, v in oas][-500:]
        p = sum(v <= lvl for v in hist) / len(hist)
        s["credit"] = (clip(1.6 * p - 0.6), f"{lvl:.2f}%، أعلى من {p:.0%} من تاريخها")
    n, f = px.get("cl_near"), px.get("cl_far")
    if _fresh(n, now) and _fresh(f, now):
        d = (n[-1][4] / f[-1][4] - 1) * 100
        s["curve"] = (clip(d / 5), f"القريب {'أعلى' if d >= 0 else 'أقل'} من البعيد بـ {abs(d):.1f}% ({'شح في المعروض' if d > .5 else 'وفرة في المعروض' if d < -.5 else 'متوازن'})")
    x = stocks_surprise(main_state, now)
    if x is not None:
        s["stocks"] = (clip(x / 5), f"{abs(x):.1f} مليون برميل {'أكثر' if x >= 0 else 'أقل'} من المتوقع")
    if funding is not None:
        s["funding"] = (clip(funding * 1e4 / 3) if abs(funding * 1e4) >= 1 else 0.0, f"متوسط أسبوع {funding * 100:+.3f}% لكل 8 ساعات")
    if view and "geo" in view:
        nt = "" if view.get("geo_confirmed") else "عناوين بلا تأكيد من حركة السوق، لا تُحسب"
        s["geo"] = (geo_level(view), nt or "أعلى قصة غير مهدّئة، والسوق يؤكدها")
        s["geo_oil"] = (geo_level(view, True), nt or "قصص الطاقة والشرق الأوسط وروسيا، والسوق يؤكدها")
    en = [(v, k) for v, k in ((_pct(px, "oil", now), 15), (_pct(px, "ttf", now), 25)) if v is not None]
    if en:
        s["energy"] = (clip(sum(v / k for v, k in en) / len(en)), " و".join(f"{'النفط' if k == 15 else 'الغاز'} {v:+.1f}%" for v, k in en) + f" {w}")
    us2 = (mac or {}).get("y2")
    jp, uk = (rates or {}).get("jp10"), (rates or {}).get("uk5")
    for k, p, q, sc in (("d_us", "ez2", us2, 25), ("d_jp", "ez10", jp, 25), ("d_uk", "ez5", uk, 20), ("ez_risk", "ez10all", (rates or {}).get("ez10"), 20), ("gilt", "uk20", uk, 20)):
        v = diff_chg((rates or {}).get(p), q, now)
        if v is not None:
            s[k] = (clip(v / sc), f"{v:+.0f} نقطة أساس خلال 4 أسابيع")
    return s


RATE = {"fed", "gap", "real", "y10", "d_us", "dxy"}
# المحرّك الأساسي: مضاعفات أوزان تقديرية، ثم يُعاد التطبيع (الكتاب 67.1: لا أوزان دائمة)
LEAD_MULT = {"inflation": dict.fromkeys(RATE, 1.4), "rate": dict.fromkeys(RATE, 1.4), "labor": dict.fromkeys(RATE, 1.25),
             "growth": {"es": 1.4, "nq": 1.4, "copper": 1.4, "soxx": 1.2}, "credit": {"credit": 2.0, "vix": 1.5, "liq": 1.3},
             "geo": {"geo": 2.0, "vix": 1.3}, "stocks": {"stocks": 1.8, "curve": 1.3}}
LEAD_NAME = {"inflation": "التضخم", "rate": "قرار الفائدة", "labor": "سوق العمل", "growth": "النمو", "credit": "ضغط الائتمان", "geo": "صدمة جيوسياسية", "stocks": "مخزونات النفط"}
KIND_LEAD = {"infl": "inflation", "rate": "rate", "labor": "labor", "unemp": "labor", "growth": "growth"}
MARKET = {"dxy", "es", "nq", "copper", "hsi", "soxx", "y10"}      # عوامل تُقاس علاقتها بالأصل ساعياً


def lead_for(key, sig, main_state, fred, now):
    """المحرّك الآن: إصدار أمريكي موثّق عالي الأهمية خلال 24 ساعة، ثم ائتمان، ثم جيوسياسة مؤكدة، ثم المخزون للنفط. None = لا محرّك واضح."""
    w = ASSETS[key]["w"]
    best = None
    if "USD" in ASSETS[key]["ccy"]:
        for a in ((main_state or {}).get("actuals") or {}).values():
            if a.get("impact") != "High" or not str(a.get("status", "")).startswith("verified") or not a.get("time"):
                continue
            t = datetime.fromisoformat(a["time"])
            k = KIND_LEAD.get(events_ctx.classify(a.get("title", ""))[0])
            if k and timedelta(0) <= now - t <= timedelta(hours=24) and (best is None or t > best[0]):
                best = (t, k)
    if best:
        return best[1]
    oas = [v for _, v in (fred or {}).get("hy_oas") or []]
    if "credit" in w and len(oas) >= 6 and oas[-1] - oas[-6] >= .3:
        return "credit"
    if "geo" in w and (sig.get("geo_oil" if key == "oil" else "geo") or (0,))[0] >= .5:
        return "geo"
    if "stocks" in w and abs((sig.get("stocks") or (0,))[0]) >= .5:
        return "stocks"
    return None


def relation(hourly, key, f, pol):
    """(مضاعف الوزن، ملاحظة) من ارتباط العوائد الساعية: 120 ساعة أولاً ثم 24 (الكتاب، الفصل 76). بلا بيانات: لا تعديل."""
    a, b = (hourly or {}).get(key), (hourly or {}).get(f)
    if not a or not b or f not in MARKET:
        return 1.0, ""
    t = sorted(set(a) & set(b))[-121:]
    if len(t) < 61:
        return 1.0, ""
    ra, rb = ([x[t[i]] / x[t[i - 1]] - 1 for i in range(1, len(t))] for x in (a, b))
    long_, short = c.pearson(ra, rb), c.pearson(ra[-24:], rb[-24:])
    if long_ is None or short is None:
        return 1.0, ""
    if short * pol < -.3:
        return .5, "علاقته بالأصل انقلبت مؤخراً، خُفّض وزنه"
    if long_ * pol < .1:
        return .5, "علاقته بالأصل ضعيفة الآن، خُفّض وزنه"
    return 1.0, ""


def cause_mult(key, f, sig):
    """السبب قبل الاتجاه: حركة لا يؤيد سببُها القناةَ المفترضة يُخفّض أثرها إلى النصف."""
    v = lambda k: (sig.get(k) or (0,))[0]
    if f in ("real", "y10") and key in ("nq", "btc") and v(f) > .25 and v("es") > .2 and v("dxy") < .3:
        return .5, "الارتفاع مع صعود الأسهم دون الدولار يشبه نمواً أقوى، أثره مشروط"
    if f == "dxy" and key in ("nq", "btc", "oil") and v("dxy") > .15 and v("y10") < .1:
        return .5, "الدولار صعد بلا تأييد من العوائد (قد يكون ضعفاً أوروبياً)"
    if f == "vix" and v("vix") > .2 and v("es") > 0:
        return .5, "VIX مرتفع والأسهم صاعدة: يصف حركة لا اتجاهاً"
    return 1.0, ""


def driver_text(key, sig):
    """سبب حركة الذهب والنفط بلغة الكتاب (60.3-60.6)."""
    v = lambda k: (sig.get(k) or (0,))[0]
    if key == "gold":
        if v("geo") >= .3 or (v("vix") > .4 and v("es") < -.2):
            return "طلب ملاذ آمن"
        if v("real") < -.2 or v("dxy") < -.2:
            return "تراجع العائد الحقيقي أو الدولار"
        if v("real") > .2 or v("dxy") > .2:
            return "ارتفاع العائد الحقيقي أو الدولار"
        return "تحوّط من التضخم" if v("bei") > .3 else "السبب غير واضح"
    if key == "oil":
        if v("geo_oil") >= .3:
            return "صدمة عرض محتملة"
        if v("copper") > .2 and v("es") > .2:
            return "تحسن الطلب"
        if v("copper") < -.2 and v("es") < -.2:
            return "ضعف الطلب"
        if abs(v("curve")) > .3 or abs(v("stocks")) > .3:
            return "شح في المعروض" if v("curve") - v("stocks") > 0 else "وفرة في المعروض"
        return "السبب غير واضح"
    return ""


def scenarios(key, b):
    """أساسي وبديل وتأكيد وإبطال (الكتاب 67.3). وصف للبيئة، لا أمر تنفيذ."""
    nm, top = ASSETS[key]["unit"], [x for x in b["components"] if x["tone"] != "flat"]
    if b["key"] == "neutral" or not top:
        return {"base": f"مختلط وغير محسوم على {nm}", "alternative": "يتضح الاتجاه إذا اتفقت العوامل الأثقل",
                "confirm": "اتفاق أول عاملين في الاتجاه نفسه", "invalidate": "لا ينطبق قبل ظهور ميل واضح"}
    want = "support" if b["key"] == "support" else "pressure"
    pro, con = [x["name"] for x in top if x["tone"] == want][:2], [x["name"] for x in top if x["tone"] != want][:1]
    way, opp = ("صعوداً", "هبوطاً") if want == "support" else ("هبوطاً", "صعوداً")
    return {"base": f"البيئة تميل {way} على {nm} بقيادة: " + " و".join(pro),
            "alternative": f"ينقلب الميل {opp} إذا تراجع أثر {pro[0]}" + (f" أو قاد {con[0]}" if con else ""),
            "confirm": f"استمرار {pro[0]} مع تحرك السعر {way}", "invalidate": f"انعكاس {pro[0]} مع تحرك السعر {opp}"}


def bias_for(key, sig, hourly=None, lead=None):
    a = ASSETS[key]
    comps, missing, adj = [], [], {}
    for f, (w, pol) in a["w"].items():
        x = sig.get("geo_oil" if f == "geo" and key == "oil" else f)
        if x is None:
            missing.append(FACTORS[f])
            continue
        m1, n1 = relation(hourly, key, f, pol)
        m2, n2 = cause_mult(key, f, sig)
        adj[f] = w * m1 * LEAD_MULT.get(lead, {}).get(f, 1.0)
        comps.append((f, w, x[0] * pol * m2, "، ".join(t for t in (x[1], n2, n1) if t)))
    cov = sum(x[1] for x in comps)
    if comps:                                          # التغطية بالأوزان الأصلية، والدرجة بالأوزان المعدّلة بعد التطبيع
        k_ = cov / sum(adj.values())
        comps = [(f, adj[f] * k_, s_, n) for f, _, s_, n in comps]
    out = {"available": cov >= MIN_COVERAGE - 1e-9, "coverage": round(cov, 2), "missing": missing, "known_gaps": a["gaps"], "components": [],
           "lead": {"key": lead, "name": LEAD_NAME[lead]} if lead else None, "cause": driver_text(key, sig)}
    if not out["available"]:
        out.update(key="na", label="غير متاح", why=f"البيانات غير كافية (التغطية {cov:.0%})")
        return out
    score = sum(w * s for _, w, s, _ in comps) / cov
    strong = [(w, s) for _, w, s, _ in comps if abs(s) >= .2]
    sg = 1 if score >= 0 else -1
    agree = sum(w for w, s in strong if s * sg > 0) / sum(w for w, _ in strong) if strong else 1.0
    k, lab = ("support", "داعم") if score >= LABEL_T else ("pressure", "ضاغط") if score <= -LABEL_T else ("neutral", "مختلط")
    conf = "مرتفعة" if cov >= .8 and agree >= .75 else "متوسطة" if cov >= .6 and agree >= .55 else "منخفضة"
    out["components"] = [{"key": f, "name": FACTORS[f], "signal": round(s, 2), "weight": round(w, 3), "contribution": round(w * s / cov, 3),
                          "tone": "support" if s >= .2 else "pressure" if s <= -.2 else "flat", "note": ltr(n)}
                         for f, w, s, n in sorted(comps, key=lambda x: -abs(x[1] * x[2]))]
    out.update(key=k, label=lab, score=round(score, 2), agreement=round(agree, 2), confidence=conf,
               force=round(min(10, 12 * sum(w * abs(s) for _, w, s, _ in comps) / cov), 1))
    out["scenarios"] = scenarios(key, out)
    return out


# ───────────── الأحداث والمخاطرة والموضع ─────────────

def parse_calendar(raw):
    out = []
    for e in raw or []:
        try:
            t = datetime.fromisoformat(e["date"]).astimezone(timezone.utc)
        except Exception:  # noqa: BLE001
            continue
        if e.get("country") in ("USD", "EUR", "JPY", "GBP", "NZD"):
            out.append({"c": e["country"], "title": e.get("title", ""), "impact": e.get("impact", ""), "t": t.isoformat(),
                        "forecast": e.get("forecast", ""), "previous": e.get("previous", "")})
    return out


CCY = {"USD": "أمريكا", "EUR": "منطقة اليورو", "JPY": "اليابان", "GBP": "بريطانيا", "NZD": "نيوزيلندا"}


def reaction(key, kind, actual, forecast):
    """أثر المفاجأة على الأصل: bull/bear/mixed. القاعدة: مفاجأة قوية = فائدة ودولار أعلى، ثم حساسية الأصل."""
    try:
        s = values.sign(actual, forecast)
    except Exception:  # noqa: BLE001
        s = None
    if not s:
        return "mixed"
    if kind == "oil":
        d = -s if key == "oil" else 0
    else:
        base, k = (-s, "labor") if kind == "unemp" else (s, kind)
        d = base * (ASSETS[key].get("hawk") or {}).get(k, 0)
    return "bull" if d > 0 else "bear" if d < 0 else "mixed"


def market_answer(hourly, kind, verdict, key, t, now):
    """الكتاب 67.3: إن تحرك السعر بوضوح عكس القراءة الأولية بعد ساعة على الأقل، فالسوق يرفضها = مختلط."""
    h = (hourly or {}).get(key) or {}
    cut = (t - timedelta(hours=1)).isoformat()             # شمعة تنتهي قبل الإصدار فعلاً (المفتاح بداية الشمعة)
    before, after = [k for k in h if k <= cut], [k for k in h if k >= t.isoformat()]
    if verdict == "mixed" or now - t < timedelta(hours=1) or len(before) < 24 or not after:
        return verdict, ""
    before.sort()
    mv = h[max(after)] / h[before[-1]] - 1
    usual = statistics.pstdev([h[before[i]] / h[before[i - 1]] - 1 for i in range(1, len(before))])
    if abs(mv) > usual and (mv > 0) != (verdict == "bull"):
        return "mixed", "السوق تحرك عكس القراءة الأولية"
    return verdict, ""


def events_for(key, cal, main_state, now, hourly=None):
    acts = {(a.get("title"), a.get("time")): a for a in ((main_state or {}).get("actuals") or {}).values()}
    past, up, later = [], [], []
    today = (now + timedelta(hours=3)).date()
    for e in sorted(cal or [], key=lambda x: x["t"]):
        kind = events_ctx.classify(e["title"])[0]
        inv = "crude oil inventor" in e["title"].lower()
        if e["c"] not in ASSETS[key]["ccy"] or not (e["impact"] == "High" or (e["impact"] == "Medium" and len(ASSETS[key]["ccy"]) > 1) or (key == "oil" and inv) or (key == "eurnzd" and "gdt" in e["title"].lower())):
            continue
        t = datetime.fromisoformat(e["t"])
        loc = t + timedelta(hours=3)
        ar = events_ctx.classify(e["title"])[1] if e["c"] == "USD" else None
        if "gdt" in e["title"].lower():
            ar = "مزاد الألبان GDT"
        name = (ar if ar and ar != "حدث اقتصادي" else e["title"]) + ("" if len(ASSETS[key]["ccy"]) == 1 else f" ({CCY[e['c']]})")
        d = (loc.date() - today).days
        day = "اليوم" if d == 0 else "أمس" if d == -1 else "غداً" if d == 1 else ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"][loc.weekday()]
        r = {"at": e["t"], "time": loc.strftime("%H:%M"), "day": day, "name": name, "title": e["title"], "importance": "High" if inv and key == "oil" else e["impact"],
             "forecast": e["forecast"], "previous": e["previous"]}
        if t > now:
            (up if d <= 1 else later).append(r)
        elif d >= -1:
            a = acts.get((e["title"], e["t"])) if e["c"] == "USD" else None
            if a and a.get("actual") and str(a.get("status", "")).startswith("verified"):
                r["actual"] = a["actual"]
                vd, why = market_answer(hourly, kind, reaction(key, kind, a["actual"], e["forecast"]), key, t, now)
                r["verdict"] = {"es": vd, "why": why}
            elif e["c"] != "USD" or indicators.no_source_reason(e["title"]):   # بلا مصدر للرقم الفعلي: لا «بانتظار الرقم»
                r["unavailable"] = True
            past.append(r)
    return past, up, later


def risk_for(rows, bias, nxt, geo, now, earn=()):
    """0-10: تذبذب الأصل نسبةً إلى سنته 40%، قرب حدث 30%، تعارض العوامل 15%، الجيوسياسة 15%."""
    cl = [r[4] for r in rows]
    ret = [cl[i] / cl[i - 1] - 1 for i in range(1, len(cl))]
    if len(ret) < 60:
        return None, None
    rv = [statistics.pstdev(ret[i - 10:i]) for i in range(10, len(ret) + 1)]
    vol = sum(v <= rv[-1] for v in rv) / len(rv) * 10
    h = (datetime.fromisoformat(nxt["at"]) - now).total_seconds() / 3600 if nxt and nxt["importance"] == "High" else 999
    ev = 10 if h <= 2 else 7 if h <= 12 else 4 if h <= 24 else 1
    if earn:                                            # أرباح شركة من السبعة الكبار خلال 48 ساعة: خطر حدث لناسداك
        ev = max(ev, 5 if len(earn) == 1 else 7)
    conf = (1 - bias.get("agreement", 1)) * 20
    score = round(.4 * vol + .3 * ev + .15 * min(10, conf) + .15 * geo * 10, 1)
    inten = bias.get("force")                          # الكتاب 62.2: الشدة قوة التأثير المحتمل، منفصلة عن الثقة
    return score, None if inten is None else max(inten, 6.0) if h <= 24 else inten


def position(rows, now):
    """السعر مقابل مدى آخر يوم مكتمل."""
    done = [r for r in rows if r[0] < now.date().isoformat()]
    ref = done[-1] if rows[-1][0] == now.date().isoformat() and done else (rows[-2] if len(rows) > 1 else None)
    if not ref:
        return {"key": "na", "text": "غير متاح"}
    p = rows[-1][4]
    return ({"key": "up", "text": "▲ فوق قمة الأمس"} if p > ref[2] else {"key": "down", "text": "▼ تحت قاع الأمس"} if p < ref[3]
            else {"key": "mixed", "text": "● داخل مدى الأمس"})


COT_WEEK, COT_4W = 0.2, 0.5        # حدود الكتاب (66.6) كنسبة من الفائدة المفتوحة؛ تعليمية غير مختبرة


def cot_chg(h, k, weeks):
    """التغيّر عن قراءة في يوم الأسبوع نفسه قبل weeks أسبوعاً (الكتاب 66.2). None إن لم توجد."""
    d = (date.fromisoformat(h[-1]["date"]) - timedelta(days=7 * weeks)).isoformat()
    old = next((x for x in h if x["date"] == d), None)
    return None if not old or k not in old or k not in h[-1] else h[-1][k] - old[k]


def cot_for(key, st, texts, now):
    """خلفية أسبوعية: الأسرع خلال أسبوع والأبطأ خلال 4 أسابيع؛ اتفاقهما = داعم أو معاكس، وغير ذلك محايد. مرشّح للثقة فقط."""
    a, hist = ASSETS[key], st.setdefault("cot_hist", {})
    try:
        got = []
        for spec in [a["cot"]] + ([a["cot_minus"]] if a.get("cot_minus") else []):
            kind, code, word = spec
            h = hist.setdefault(code, [])
            if texts and texts.get(kind):
                r = parse_cot(texts[kind], kind, code, word)
                if not any(x["date"] == r["date"] for x in h):
                    h.append(r)
                    h.sort(key=lambda x: x["date"])
                    del h[:-24]
            if not h or (now.date() - date.fromisoformat(h[-1]["date"])).days > 21:
                return None
            slow = "slow" if kind == "fin" else "fast"
            got.append((h[-1]["date"], cot_chg(h, "fast", 1), cot_chg(h, slow, 4)))
        roll = now.month in (3, 6, 9, 12) and abs(now.day - c.third_friday(now.year, now.month).day) <= 7
        out = {"date": min(x[0] for x in got), "roll_week": roll, "verdict": None, "note": ""}
        if any(x[1] is None for x in got):
            return {**out, "note": "يتجمّع التاريخ: تلزم قراءة من يوم الأسبوع نفسه"}
        sub = lambda i: None if any(x[i] is None for x in got) else got[0][i] - (got[1][i] if len(got) > 1 else 0)
        f, s4 = sub(1), sub(2)
        way = lambda v, t: "up" if v >= t else "down" if v <= -t else "flat"
        if s4 is None:                                   # أقل من 4 أسابيع: محايد حتى يكتمل الشرطان
            return {**out, "verdict": "flat", "fast": way(f, COT_WEEK), "note": "الخلفية الشهرية تتجمّع"}
        w1, w2 = way(f, COT_WEEK), way(s4, COT_4W)
        return {**out, "verdict": w1 if w1 == w2 else "flat", "fast": w1, "slow": w2}
    except Exception as e:  # noqa: BLE001
        st.setdefault("sources", {})["cot_" + key] = {"ok": False, "at": now.isoformat(), "why": str(e)[:120]}
        return None


def cot_filter(b, cot):
    """COT لا يغيّر الاتجاه: معارضته للقراءة تخفض الثقة درجة واحدة وتُذكر (الكتاب 66.6)."""
    v = (cot or {}).get("verdict")
    if b["key"] not in ("support", "pressure") or v not in ("up", "down"):
        return
    if (v == "up") == (b["key"] == "support"):
        b["cot_note"] = "تقرير COT يتفق مع القراءة"
    else:
        b["confidence"] = {"مرتفعة": "متوسطة"}.get(b["confidence"], "منخفضة")
        b["cot_note"] = "تقرير COT يعارض القراءة، خُفّضت الثقة"


def carry(key, b, st, now):
    """القراءة تستمر حتى يتغير الدليل (الكتاب 91): بلا تغيير / أقوى / أضعف / استُبدلت، مقارنةً بآخر يوم سابق."""
    box = st.setdefault("bias_days", {}).setdefault(key, [])
    d = now.date().isoformat()
    prev = [x for x in box if x["d"] < d]
    if b["available"]:
        box[:] = (prev + [{"d": d, "k": b["key"], "s": b["score"]}])[-10:]
    if not prev or not b["available"]:
        return ""
    p = prev[-1]
    if p["k"] != b["key"]:
        return "القراءة السابقة لم تعد صالحة" if p["k"] != "neutral" else "تكوّن ميل جديد"
    x = abs(b["score"]) - abs(p["s"])
    return "أقوى من أمس" if x >= .1 else "أضعف من أمس" if x <= -.1 else "بلا تغيير"


def standing_lead(key, lead, st, now):
    """في يوم بلا محرّك جديد يبقى محرّك آخر حدث مهم (الكتاب 90.1)، حتى 7 أيام. (المحرّك، مستمر؟)"""
    box = st.setdefault("leads", {})
    if lead:
        box[key] = {"k": lead, "at": now.isoformat()}
        return lead, False
    e = box.get(key)
    if e and now - datetime.fromisoformat(e["at"]) <= timedelta(days=7):
        return e["k"], True
    return None, False


# ───────────── البناء ─────────────

def market_agrees(rows, b):
    """هل حركة السعر خلال 5 أيام تتفق مع القراءة؟ يُذكر الخلاف صراحة (الكتاب 67.2)."""
    if b["key"] not in ("support", "pressure") or len(rows) < 26:
        return "غير حاسم"
    cl = [r[4] for r in rows]
    mv, sd = cl[-1] / cl[-6] - 1, statistics.pstdev([cl[i] / cl[i - 1] - 1 for i in range(len(cl) - 20, len(cl))]) * math.sqrt(5)
    if abs(mv) < .5 * sd:
        return "غير حاسم"
    return "السعر يؤكد" if (mv > 0) == (b["key"] == "support") else "السعر يعارض"


def gamma_fresh(g, now, days=5):
    """خيارات أقدم من خمسة أيام (أطول من أي عطلة أسبوع ممتدة) لا تُعرض كأنها حالية؛ المصدر قد يعيد ملفاً قديماً بلا خطأ."""
    if not g or not g.get("ok"):
        return g
    at = datetime.fromisoformat(g["at"])
    if now - at <= timedelta(days=days):
        return g
    return {"ok": False, "reason": "بيانات الخيارات عند المصدر قديمة، فلا تُعرض. آخر تحديث لها: %s" % at.strftime("%d/%m/%Y")}


LEVELS = ("call_wall", "put_wall", "flip")


def gamma_day(st, key, g):
    """أول لقطة في يوم الجلسة (الأساس) ونقاط المستويات خلاله، كما في S&P 500. تُحفظ بوحدة الصندوق وتُعرض كلها بنسبة التحويل الحالية،
    فلا يظهر تغيّر النسبة تغيّراً في المستوى. اليوم بتقويم نيويورك، وللبيتكوين UTC. يُعيد نسخة من g فيها day."""
    if not g or not g.get("ok") or not g.get("ratio"):
        return g
    at = datetime.fromisoformat(g["at"])
    day = (at.astimezone(timezone.utc) if key == "btc" else gm.to_ny(at)).date().isoformat()
    box = st.setdefault("gday", {})
    d = box.get(key)
    raw = lambda v, r: None if v is None else v / r
    if not d or d["day"] != day:
        d = box[key] = {"day": day, "base": {k: g.get(k) for k in LEVELS + ("at", "ratio", "spot", "strikes", "exp")}, "pts": []}
    if not d["pts"] or d["pts"][-1]["t"] < g["at"]:
        d["pts"] = (d["pts"] + [dict({"t": g["at"], "s": raw(g["spot"], g["ratio"])}, **{k: raw(g.get(k), g["ratio"]) for k in LEVELS})])[-110:]
    r, b = g["ratio"], d["base"]
    fx = lambda v, m: None if v is None else round(v * m, 5)
    m = r / b["ratio"]
    lv = lambda o: dict(o, **{k: fx(o.get(k), m) for k in LEVELS})
    e = b["exp"]
    base = dict(lv(b), spot=fx(b["spot"], m), strikes=[{"k": fx(x["k"], m), "net": x["net"]} for x in b["strikes"]],
                exp=dict(e, sets={k: lv(v) for k, v in e["sets"].items()})) if b["at"] < g["at"] else None
    return dict(g, day={"base": base, "pts": [{k: (v if k == "t" else fx(v, r)) for k, v in p.items()} for p in d["pts"]]})


def build(now, px, st, main_state, view, rates, funding, cal, texts, gammas, news, hourly=None, earn=None):
    fc = (main_state or {}).get("fred_cache") or {}
    dec = lambda n: {k: runner._fred_dec(v.get("d")) for k, v in (fc.get(n) or {}).items()}
    fred = dec("fred")
    sig = raw_signals(px, fred, dec("macro"), rates, funding, view, main_state, now)
    out = {}
    for key, a in ASSETS.items():
        rows = px.get(key)
        base = {"key": key, "name": a["name"], "unit": a["unit"], "asset": key, "live": True, "published_at": now.isoformat(), "updated": dashboard._baghdad(now)}
        if not rows or len(rows) < 30 or not _fresh(rows, now, 5):
            out[key] = {**base, "error": "لا سعر حديث لهذا الأصل"}
            continue
        lead, old = standing_lead(key, lead_for(key, sig, main_state, fred, now), st, now)
        own = momentum(rows)
        b = bias_for(key, {**sig, **({"mom": own} if own else {})}, hourly, lead)
        if b["lead"] and old:
            b["lead"]["standing"] = True
        cot = cot_for(key, st, texts, now)
        cot_filter(b, cot)
        change = carry(key, b, st, now)
        past, up, later = events_for(key, cal, main_state, now, hourly)
        nxt = next((e for e in up + later if e["importance"] == "High"), (up + later or [None])[0])
        risk, inten = risk_for(rows, b, nxt, geo_level(view, key == "oil"), now, earnings.soon(earn, now) if key == "nq" else ())
        pos = position(rows, now)
        out[key] = {**base, "price": round(rows[-1][4], a["dec"]), "chg1": round((rows[-1][4] / rows[-2][4] - 1) * 100, 2), "bar_date": rows[-1][0],
                    "bias": b, "pos_text": pos["text"], "market_agree": market_agrees(rows, b),
                    "verdict": {"available": b["available"], "bias": {"key": b["key"]}, "confidence": b.get("confidence", ""), "lean": {"key": pos["key"]},
                                "intensity": None if inten is None else {"score": inten, "word": dashboard._intensity_word(inten)}},
                    "risk": {"score": risk, "label": c.level(risk) if risk is not None else "غير متاح"},
                    "change": change, "quiet": not any(e["importance"] == "High" and timedelta(0) <= abs(now - datetime.fromisoformat(e["at"])) <= timedelta(hours=24) for e in past + up),
                    "cot": cot, "cot_basis": "الأموال المُدارة" if a["cot"][0] == "dis" else "الصناديق ذات الرافعة",
                    "events_past": past, "events": up, "events_next": later[:3], "next_event": nxt,
                    "holidays": holidays.upcoming(key, now),
                    "week_news": dashboard._week_news(news.get(key), now) if news.get(key) else None,
                    "gamma": gammas.get(key) or ({"ok": False, "reason": NO_GAMMA} if not a.get("etf") else {"ok": False, "reason": "تعذّر جلب بيانات الخيارات الآن"})}
    return {"published_at": now.isoformat(), "experimental": True, "note": "تجريبي: الأوزان تقديرية غير معايَرة", "order": list(ASSETS), "assets": out, "earnings": earn or [],
            "sources": st.get("sources", {})}


def log_history(res, now, path=HISTORY):
    """سطر واحد لكل أصل في كل يوم عمل بعد 11:30 UTC (الموعد نفسه لتقرير ما قبل الافتتاح)."""
    if now.weekday() >= 5 or now.hour * 60 + now.minute < 690:
        return 0
    d, seen, new = now.date().isoformat(), set(), not os.path.exists(path)
    if not new:
        with open(path, encoding="utf-8") as f:
            seen = {(r["date"], r["asset"]) for r in csv.DictReader(f)}
    n = 0
    with open(path, "a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(HIST_COLS)
        for k, a in res["assets"].items():
            if (d, k) not in seen and not a.get("error") and a["bias"]["available"]:
                w.writerow([d, k, a["bias"]["score"], a["bias"]["key"], a["price"]])
                n += 1
    return n


def report(path=HISTORY, h=5):
    """نسبة إصابة الاتجاه بعد h أيام مسجّلة. الأيام المختلطة لا تُحسب."""
    by = {}
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            by.setdefault(r["asset"], []).append(r)
    lines = []
    for k, rows in by.items():
        t = [(1 if rows[i]["key"] == "support" else -1) * (float(rows[i + h]["close"]) / float(rows[i]["close"]) - 1)
             for i in range(len(rows) - h) if rows[i]["key"] in ("support", "pressure")]
        ok = sum(x > 0 for x in t)
        lines.append(f"{ASSETS[k]['name']}: " + (f"{ok}/{len(t)} ({ok / len(t):.0%})" if len(t) >= 20 else f"{len(t)} حالة فقط، أقل من 20 ولا يُحكم عليها"))
    return "\n".join(lines)


def run(now=None, docs="docs"):
    now = now or datetime.now(timezone.utc)
    st, main_state = _load(STATE, {}), _load(runner.STATE_FILE, {})
    view = _load(os.path.join(docs, "data.json"), None)
    px, bad = fetch_prices(now)
    st.setdefault("sources", {})["prices"] = {"ok": not bad, "at": now.isoformat(), "why": "، ".join(bad)}
    day = 60 * 8
    rates = {"ez2": cached(st, "ez2", day, now, lambda: _ecb("2Y")), "ez5": cached(st, "ez5", day, now, lambda: _ecb("5Y")), "ez10": cached(st, "ez10", day, now, lambda: _ecb("10Y")),
             "jp10": cached(st, "jp10", day, now, _mof), "uk5": cached(st, "uk5", day, now, lambda: _boe(now)),
             "ez10all": cached(st, "ez10all", day, now, lambda: _ecb("10Y", "C")), "uk20": cached(st, "uk20", day, now, lambda: _boe(now, "IUDLNPY"))}
    funding = cached(st, "funding", 120, now, lambda: _funding(now), 24)
    cal = cached(st, "calendar", 240, now, lambda: parse_calendar(c.fetch_calendar()))
    texts = None
    last = (st.get("cot_fetch") or "")
    if not last or now - datetime.fromisoformat(last) > timedelta(hours=8):
        try:
            texts = _cot_rows()
            st["cot_fetch"] = now.isoformat()
            st["sources"]["cot"] = {"ok": True, "at": now.isoformat()}
        except Exception as e:  # noqa: BLE001
            st["sources"]["cot"] = {"ok": False, "at": now.isoformat(), "why": str(e)[:120]}
    for k in ASSETS:                                 # نسخة محفوظة قبل فصل الاستحقاقات: تُجلب من جديد
        if "exp" not in ((st.get("cache", {}).get("gamma_" + k) or {}).get("v") or {"exp": 1}):
            st["cache"].pop("gamma_" + k)
    gammas = {k: cached(st, "gamma_" + k, 25, now, (lambda k=k: fetch_gamma_btc(now) if k == "btc" else fetch_gamma_etf(k, now)), 90)
              for k, a in ASSETS.items() if a.get("etf")}
    for k, g in list(gammas.items()):
        gammas[k] = gamma_fresh(g, now)
        if g and g.get("ok") and not gammas[k]["ok"]:
            st["sources"]["gamma_" + k] = {"ok": False, "at": now.isoformat(), "why": "بيانات قديمة منذ " + g["at"][:10]}
        try:
            gammas[k] = gamma_day(st, k, gammas[k])
        except Exception as e:  # noqa: BLE001
            print("تعذّر سجل مستويات الجاما", k, str(e)[:120])
    runner.ASSET_NEWS.update(NEWS)

    def get_news(k):
        data, failed = runner.fetch_week_news(now, k)
        if not data:
            raise ValueError("لا أخبار")
        return {"data": data, "at": now.isoformat(), "failed": failed}
    news = {k: cached(st, "news_" + k, 90, now, lambda k=k: get_news(k), 48) for k in ASSETS}
    news = {k: ({**v, "asset": k} if v else v) for k, v in news.items()}      # ليطبّق العرض فلتر الأصل على المحفوظ أيضاً
    old = ((st.get("cache") or {}).get("earnings") or {}).get("v")
    earn = cached(st, "earnings", earnings.ttl(old, now), now, lambda: earnings.fetch(now))
    hourly = {}
    try:
        hourly = fetch_hourly(now)
        st["sources"]["hourly"] = {"ok": True, "at": now.isoformat()}
    except Exception as e:  # noqa: BLE001
        st["sources"]["hourly"] = {"ok": False, "at": now.isoformat(), "why": str(e)[:120]}
    res = build(now, px, st, main_state, view, rates, funding, cal, texts, gammas, news, hourly, earn)
    log_history(res, now)
    os.makedirs(docs, exist_ok=True)
    dashboard._write_json(os.path.join(docs, "assets.json"), res)
    dashboard._write_json(STATE, st)
    for k, a in res["assets"].items():
        print(k, a.get("error") or (a["bias"]["label"], a["bias"]["coverage"], "جاما" if a["gamma"]["ok"] else "بلا جاما"))
    for k, s in st["sources"].items():
        if not s["ok"]:
            print("مصدر متعذّر:", k, s.get("why", ""))
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", action="store_true")
    if ap.parse_args().report:
        print(report() if os.path.exists(HISTORY) else "لا سجل بعد")
    else:
        run()
