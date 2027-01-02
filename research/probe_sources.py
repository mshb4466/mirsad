import urllib.request, re
def g(u, ua="Mirsad/1.0 (+https://github.com/mshb4466/mirsad)"):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": ua}), timeout=40) as r: return r.read().decode("utf-8", "replace")
    except Exception as x: return "ERR %s %s" % (type(x).__name__, getattr(x, "code", ""))
T = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data=%s&field_tdr_date_value_month=%s"
for d, m in (("daily_treasury_yield_curve", "202612"), ("daily_treasury_yield_curve", "202701"), ("daily_treasury_real_yield_curve", "202612")):
    t = g(T % (d, m)); i = t.rfind("<m:properties>"); print("OUT", d, m, len(t), t.count("<entry>"), re.sub(r"\s+", " ", t[i:i + 1500]) if i > 0 else t[:200])
for s in ("VIX", "VIX3M"):
    t = g("https://cdn.cboe.com/api/global/us_indices/daily_prices/%s_History.csv" % s); print("OUT", s, len(t), t[:60].replace("\n", "|"), t[-120:].replace("\n", "|").replace("\r", ""))
import os, json, urllib.parse
K = os.environ["FRED_API_KEY"]
for s in "DFII10 T10YIE T5YIFR DFII5 WRESBAL BAMLC0A0CM BAMLH0A0HYM2 CIVPART AWHAETP USPRIV USGOVT CUSR0000SAH1 CUSR0000SASLE CUSR0000SACL1E CPIENGSL CPIUFDSL PERMIT HOUST EXHOSLUSM495S HSN1F BOPGSTB DGDSRL1A225NBEA DPCERY2Q224SBEA A014RY2Q224SBEA A007RY2Q224SBEA A019RY2Q224SBEA A822RY2Q224SBEA A006RY2Q224SBEA IORB RRPONTSYAWARD DFEDTARU DFEDTARL EFFR TCU T10Y3M T10Y2Y MANEMP RSMVPD RSGASS RSBMGESD RSFSDP RSAFS".split():
    try:
        q = lambda p, **k: json.loads(urllib.request.urlopen("https://api.stlouisfed.org/fred/%s?%s" % (p, urllib.parse.urlencode(dict(k, api_key=K, file_type="json"))), timeout=30).read())
        m = q("series", series_id=s)["seriess"][0]; o = q("series/observations", series_id=s, sort_order="desc", limit=2)["observations"]
        print("OUT F", s, "|", m["title"][:90], "|", m["units_short"], m["frequency_short"], m["last_updated"][:10], [(x["date"], x["value"]) for x in o])
    except Exception as x: print("OUT F", s, type(x).__name__, getattr(x, "code", ""))
