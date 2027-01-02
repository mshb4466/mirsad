#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
مِرصاد — المصادر البديلة. لا تُستعمل إلا حين يفشل المصدر الأصلي، وكل رقم بديل يُذكر مصدره في problems.
العقود والأسهم: سعر CBOE المتأخر (SPY/QQQ/GLD/USO تُوصل بآخر إغلاق محفوظ للعقد)، العوائد: الخزانة الأمريكية،
VIX3M: ملف CBOE اليومي، الدولار والين: أسعار البنك المركزي الأوروبي، الأخبار: قنوات CNBC وMarketWatch وYahoo.
لا بديل مجاني مكافئ: غاما CBOE، فروق الائتمان (تبقى آخر قيمة محفوظة بتاريخها)، MOVE وداكس وهانغ سنغ.
"""
import csv
import io
import json
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone

UA = {"User-Agent": "Mozilla/5.0 (mirsad-collector)"}
PROXY = {"es": "SPY", "nq": "QQQ", "gold": "GLD", "oil": "USO", "spy": "SPY", "rsp": "RSP", "hyg": "HYG", "ief": "IEF", "xlf": "XLF", "kre": "KRE"}
YIELD = {"y10": "BC_10YEAR", "y5": "BC_5YEAR", "y30": "BC_30YEAR", "irx": "BC_3MONTH"}
FRED_ALT = {"DGS2": ("nominal", "BC_2YEAR", None), "DGS10": ("nominal", "BC_10YEAR", None), "DGS3MO": ("nominal", "BC_3MONTH", None), "DGS6MO": ("nominal", "BC_6MONTH", None), "DGS1": ("nominal", "BC_1YEAR", None),
            "T10Y2Y": ("nominal", "BC_10YEAR", "BC_2YEAR"), "T10Y3M": ("nominal", "BC_10YEAR", "BC_3MONTH"),
            "DFII10": ("real", "TC_10YEAR", None), "T10YIE": ("be", "BC_10YEAR", "TC_10YEAR")}
DXY = {"EUR": .576, "JPY": .136, "GBP": .119, "CAD": .091, "SEK": .042, "CHF": .036}
KEEP, WRITE_H, MAX_GAP, BUDGET_S = 70, 6, 5, 75
NAME = {"cboe": "CBOE", "ust": "الخزانة الأمريكية", "ecb": "البنك المركزي الأوروبي"}


def _get(url, timeout=40):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


# ───────── المصادر ─────────

def _chain(url):
    """ملفات خيارات CBOE بنفس عميل خريطة الغاما المستعمل أصلاً."""
    import gamma
    return json.dumps(gamma.fetch(url, tries=1)[0]).encode("utf-8")


def cboe_quote(sym, get=_get):
    """(تاريخ الجلسة، السعر) من ترويسة ملف خيارات CBOE. الملف كبير: لا يُطلب إلا عند الحاجة."""
    url = f"https://cdn.cboe.com/api/global/delayed_quotes/options/{sym}.json"
    d = json.loads((_chain if get is _get else get)(url).decode("utf-8"))["data"]
    tm = str(d.get("last_trade_time") or "")
    at, closed = tm[:10], tm[11:16] >= "16:00"
    px = (d.get("close") if closed else None) or d.get("current_price") or d.get("close")      # بعد الإغلاق: سعر الإغلاق لا سعر ما بعد الجلسة
    if not px or float(px) <= 0 or not re.fullmatch(r"\d{4}-\d\d-\d\d", at):
        raise ValueError("لا سعر صالح")
    return at, float(px)


def cboe_csv(name, get=_get):
    rows = list(csv.DictReader(io.StringIO(get(f"https://cdn.cboe.com/api/global/us_indices/daily_prices/{name}_History.csv").decode("utf-8"))))
    out = [(datetime.strptime(r["DATE"], "%m/%d/%Y").date().isoformat(), float(r["CLOSE"])) for r in rows[-90:]]
    return out


def treasury(now, kind="nominal", months=4, get=_get):
    """{تاريخ: {حقل: نسبة}} من ملف الخزانة اليومي. شهر بلا بيانات بعد (أول يوم) يعيد 404 فيُتخطى."""
    data = {"nominal": "daily_treasury_yield_curve", "real": "daily_treasury_real_yield_curve"}[kind]
    out, y, m, ok = {}, now.year, now.month, 0
    for _ in range(months):
        try:
            t = get("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml"
                    f"?data={data}&field_tdr_date_value_month={y}{m:02d}").decode("utf-8")
            ok += 1
            for p in re.findall(r"<m:properties>(.*?)</m:properties>", t, re.S):
                d = re.search(r"<d:NEW_DATE[^>]*>(\d{4}-\d\d-\d\d)", p)
                if d:
                    out[d.group(1)] = {k: float(v) for k, v in re.findall(r"<d:([BT]C_\w+)[^>]*>(-?[\d.]+)<", p)}
        except Exception:  # noqa: BLE001
            pass
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    if not ok or not out:
        raise RuntimeError("ملف الخزانة غير متاح")
    return out


def ecb(now, days=100, get=_get):
    a = (now - timedelta(days=days)).date().isoformat()
    r = json.loads(get(f"https://api.frankfurter.dev/v1/{a}..?base=USD&symbols={','.join(DXY)}").decode("utf-8"))["rates"]
    if not r:
        raise ValueError("لا أسعار صرف")
    return r


def dxy_of(x):
    v = 50.14348112
    for k, w in DXY.items():
        v *= x[k] ** w
    return v


# ───────── الأسعار اليومية ─────────

def remember(state, prices, now):
    """آخر إغلاقات ناجحة لكل رمز، تُكتب كل 6 ساعات (وفوراً إن جاء السعر من بديل حتى لا تنقطع السلسلة)."""
    cache = state.setdefault("price_cache", {})
    for k, it in prices.items():
        cl, e = it.get("closes"), cache.get(k)
        if not cl:
            continue
        try:
            if e and not it.get("backup") and now - datetime.fromisoformat(e["at"]) < timedelta(hours=WRITE_H):
                continue
        except Exception:  # noqa: BLE001
            pass
        cache[k] = {"at": now.isoformat(), "d": " ".join(f"{d[2:].replace('-', '')}:{v:.6g}" if v < 1000 else f"{d[2:].replace('-', '')}:{v:.2f}" for d, v in cl[-KEEP:])}


def recall(state, key):
    out = []
    for p in ((state.get("price_cache") or {}).get(key) or {}).get("d", "").split():
        d, v = p.split(":")
        out.append((f"20{d[:2]}-{d[2:4]}-{d[4:]}", float(v)))
    return out


def merge(old, new):
    return sorted({**dict(old), **dict(new)}.items())[-KEEP:]


def item(sym, closes, src, today):
    """نفس شكل عنصر collector.fetch_prices. None إن كانت السلسلة قصيرة أو فيها انقطاع (فلا يُحسب تغيّر يومي كاذب)."""
    if len(closes) < 6:
        return None
    ds = [date.fromisoformat(d) for d, _ in closes[-6:]]
    if (today - ds[-1]).days > MAX_GAP or any((b - a).days > MAX_GAP for a, b in zip(ds, ds[1:])):
        return None
    c = [v for _, v in closes]
    return {"symbol": sym, "last": c[-1], "chg1": (c[-1] / c[-2] - 1) * 100, "chg3": (c[-1] / c[-4] - 1) * 100, "chg5": (c[-1] / c[-6] - 1) * 100,
            "diff1": c[-1] - c[-2], "bar_time": ds[-1].isoformat() + "T00:00:00+00:00", "closes": closes[-KEEP:], "backup": src}


def fill_prices(prices, problems, now, state, symbols, get=_get, clock=time.monotonic):
    """يكمل الرموز التي فشل جلبها فقط. لا يلمس رمزاً وصل من المصدر الأصلي."""
    miss = [k for k in symbols if k not in prices]
    used, memo, t0 = {}, {}, clock()

    def once(name, fn):
        if name not in memo:
            try:
                memo[name] = fn()
            except Exception as e:  # noqa: BLE001
                memo[name] = e
        if isinstance(memo[name], Exception):
            raise memo[name]
        return memo[name]

    for k in miss:
        if clock() - t0 > BUDGET_S:
            break
        old, src = recall(state, k), None
        try:
            if k in YIELD:
                src = "ust"
                new = [(d, v[YIELD[k]]) for d, v in once("ust", lambda: treasury(now, get=get)).items() if YIELD[k] in v]
            elif k == "vix3m":
                src, new = "cboe", cboe_csv("VIX3M", get)
            elif k == "vix":
                src, new = "cboe", cboe_csv("VIX", get)
                try:
                    new = merge(new, [cboe_quote("_VIX", get)])
                except Exception as e:  # noqa: BLE001
                    print("VIX من الملف اليومي وحده:", e)
            elif k in ("dxy", "jpy"):
                src = "ecb"
                new = [(d, dxy_of(x) if k == "dxy" else x["JPY"]) for d, x in once("ecb", lambda: ecb(now, get=get)).items() if set(DXY) <= set(x)]
                old = []                    # سعر التثبيت الأوروبي لا يُخلط بإغلاق نيويورك: السلسلة كلها من مصدر واحد
            elif k in PROXY or k[:2] in ("m_", "b_"):
                src, s = "cboe", PROXY.get(k) or k[2:]
                d, px = once("q" + s, lambda: cboe_quote(s, get))
                if k in ("es", "nq", "gold", "oil"):
                    ref = dict(recall(state, k + "~" + s) or [])
                    base = dict(old)
                    common = sorted(x for x in base if x in ref and x < d) or sorted(x for x in base if x in ref)
                    if not common:
                        continue
                    px *= base[common[-1]] / ref[common[-1]]
                new = [(d, px)]
            else:
                continue
            it = item(symbols[k], merge(old, new), src, now.date())
            if it:
                prices[k] = it
                used.setdefault(src, []).append(k)
        except Exception as e:  # noqa: BLE001
            print(f"البديل لم ينفع لـ {k}: {type(e).__name__} {str(e)[:80]}")
    for s, ks in used.items():
        problems.append(f"أسعار من مصدر بديل ({NAME[s]}) لـ {len(ks)} رمزاً: {'، '.join(ks[:8])}")
    remember(state, prices, now)
    return used


def remember_proxies(state, now, fetch=None):
    """إغلاقات SPY/QQQ/GLD/USO بجانب العقود: بها يُوصل البديل بالعقد. مرة كل 20 ساعة، فشل ناعم."""
    cache, left = state.setdefault("price_cache", {}), {}
    for k, s in (("es", "SPY"), ("nq", "QQQ"), ("gold", "GLD"), ("oil", "USO")):
        e = cache.get(f"{k}~{s}")
        if not e or now - datetime.fromisoformat(e["at"]) > timedelta(hours=20):
            left[k] = s
    if not left:
        return

    def yf_(s):
        import yfinance as yf
        h = yf.Ticker(s).history(period="1mo", interval="1d", auto_adjust=False).dropna(subset=["Close"])
        return [(t.to_pydatetime().date().isoformat(), float(v)) for t, v in h["Close"].items()]
    for k, s in left.items():
        try:
            rows = (fetch or yf_)(s)
            if rows:
                cache[f"{k}~{s}"] = {"at": now.isoformat(), "d": " ".join(f"{d[2:].replace('-', '')}:{v:.6g}" for d, v in rows[-20:])}
        except Exception as e:  # noqa: BLE001
            print(f"تعذّر حفظ إغلاق {s}: {e}")


# ───────── سلاسل FRED التي لها أصل عند الخزانة ─────────

def fill_fred(got, series, now, problems, get=_get, old=None):
    """old: {مفتاح: سلسلة محفوظة} يُضاف إليها الجديد فلا يقصر التاريخ."""
    want = {k: FRED_ALT[s] for k, s in series.items() if k not in got and s in FRED_ALT}
    if not want:
        return []
    done = []
    try:
        nom = treasury(now, "nominal", get=get) if any(w[0] != "real" for w in want.values()) else {}
        real = treasury(now, "real", get=get) if any(w[0] != "nominal" for w in want.values()) else {}
    except Exception as e:  # noqa: BLE001
        print("بديل الخزانة لم ينفع:", e)
        return []
    for k, (kind, a, b) in want.items():
        A, B = (real, real) if kind == "real" else (nom, real if kind == "be" else nom)
        rows = [(d, round(A[d][a] - (B[d][b] if b else 0), 2)) for d in sorted(A) if a in A[d] and (not b or b in B.get(d, {}))]
        if len(rows) >= 30:
            got[k] = sorted({**dict((old or {}).get(k) or []), **dict(rows)}.items())
            done.append(k)
    if done:
        problems.append(f"عوائد من مصدر بديل ({NAME['ust']}) لـ {len(done)} سلسلة")
    return done


# ───────── الأخبار ─────────

FEEDS = [("CNBC", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10000664"),
         ("CNBC", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100727362"),
         ("MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_topstories"),
         ("Yahoo Finance", "https://feeds.finance.yahoo.com/rss/2.0/headline?s=%5EGSPC&region=US&lang=en-US")]
_feeds = {}


def groups(query):
    """'(Fed OR "Jerome Powell") (rate) when:7d' ← مجموعات: يكفي لفظ واحد من كل مجموعة."""
    q = re.sub(r"when:\S+|-\S+", " ", query)
    gs = re.findall(r"\(([^()]*)\)", q) or [q]
    return [[t.strip('" ').lower() for t in re.split(r"\s+OR\s+", g) if t.strip('" ')] for g in gs]


def matches(title, query):
    t = title.lower()
    return all(any(re.search(rf"\b{re.escape(w)}\b", t) for w in g) for g in groups(query))


def news_root(query, primary, get=_get):
    """عناوين Google، فإن فشل الطلب فعناوين القنوات البديلة المطابقة لنفس الكلمات، بالشكل نفسه (item/title/pubDate/source)."""
    try:
        r = primary()
        _feeds["ok"] = _feeds.get("ok", 0) + 1
        return r
    except Exception as e:  # noqa: BLE001
        err = e
        _feeds["bad"] = _feeds.get("bad", 0) + 1
    if "rows" not in _feeds:
        for src, u in FEEDS:
            try:
                _feeds.setdefault("rows", []).extend((src, i) for i in ET.fromstring(get(u, 20)).iter("item"))
            except Exception:  # noqa: BLE001
                continue
        _feeds.setdefault("rows", [])
    if not _feeds["rows"]:
        raise err
    root = ET.Element("rss")
    for src, i in _feeds["rows"]:
        t = (i.findtext("title") or "").strip()
        if t and matches(t, query):
            n = ET.SubElement(root, "item")
            ET.SubElement(n, "title").text, ET.SubElement(n, "pubDate").text = t, i.findtext("pubDate")
            ET.SubElement(n, "source").text = src
    return root


def news_used():
    """المصدر الأصلي متوقف فعلاً: فشل نصف الطلبات فأكثر. تعثّر طلب واحد يكمله البديل بلا رسالة."""
    return _feeds.get("bad", 0) > 0 and _feeds["bad"] >= _feeds.get("ok", 0)
