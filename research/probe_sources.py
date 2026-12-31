"""فحص مؤقت للمصادر الرسمية المجانية. لا يطبع المفاتيح ولا يكتب شيئاً."""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

F, E = os.environ.get("FRED_API_KEY", "").strip(), os.environ.get("EIA_API_KEY", "").strip()
print("keys", bool(F), bool(E))


def hide(t):
    for k in (F, E):
        if k:
            t = str(t).replace(k, "***")
    return t


def get(url, n=400):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=25) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as x:
        return "HTTP %d %s" % (x.code, hide(x.read().decode("utf-8", "replace")[:n]))
    except Exception as x:
        return "ERR " + type(x).__name__


def fred(path, **k):
    return get("https://api.stlouisfed.org/fred/" + path + "?" + urllib.parse.urlencode(dict(k, api_key=F, file_type="json")))


G = "A191RL1Q225SBEA"
Q = dict(series_id=G, observation_start="2026-07-01", observation_end="2026-07-01")
for a, z in (("2026-12-22", "2026-12-27"), ("2026-12-22", "2027-01-04"), ("2026-12-22", "9999-12-31")):
    print("vint", a, z, hide(fred("series/vintagedates", series_id=G, realtime_start=a, realtime_end=z))[:300])
print("vintobs", hide(fred("series/observations", realtime_start="2026-12-23", realtime_end="2026-12-23", **Q))[:500])
print("allobs", hide(fred("series/observations", realtime_start="1776-07-04", realtime_end="9999-12-31", **Q))[:900])
for s in ("RSFSXMV", "RSAFS", "RSMVPD", "RSGASS", "RSBMGESD", "RSFSDP", "ADPMNUSNERSA", "WCESTUS1", "UMCSENT", "MICH"):
    m = fred("series", series_id=s)
    try:
        u = json.loads(m)["seriess"][0]["last_updated"]
    except Exception:
        u = m[:160]
    o = fred("series/observations", series_id=s, sort_order="desc", limit=3)
    try:
        o = [(x["date"], x["value"]) for x in json.loads(o)["observations"]]
    except Exception:
        o = o[:160]
    print(s, hide(u), hide(o))
r = get("https://api.eia.gov/v2/petroleum/stoc/wstk/data/?" + urllib.parse.urlencode({
    "api_key": E, "frequency": "weekly", "data[0]": "value", "facets[series][]": "WCESTUS1",
    "sort[0][column]": "period", "sort[0][direction]": "desc", "length": "4"}))
try:
    r = [(x["period"], x["value"]) for x in json.loads(r)["response"]["data"]]
except Exception:
    r = r[:500]
print("EIA", hide(r))
print("EIA-CSV", get("https://ir.eia.gov/wpsr/table1.csv")[:700].replace("\n", " / "))
