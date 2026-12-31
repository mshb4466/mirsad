import sys, re; sys.path.insert(0, ".")
from datetime import datetime, timezone, date
import collector as c, extras, indicators
now = datetime.now(timezone.utc); T = lambda *a: datetime(*a, tzinfo=timezone.utc)
print("OUT oil", tuple(extras.fetch_oil(now, c)), extras.fetch_oil(now, c).src)
print("OUT gdp", extras.fetch_gdp_vintage(now, c, "A191RL1Q225SBEA", date(2026, 7, 1), date(2026, 12, 23)))
ev = [dict(title=t, time=x, impact="High", forecast=f, previous="", country="USD") for t, x, f in (
    ("Final GDP q/q", T(2026,12,23,13,30), "4.3%"), ("Core Retail Sales m/m", T(2026,12,16,13,30), "-0.1%"), ("ADP Non-Farm Employment Change", T(2026,12,2,13,15), ""),
    ("Revised UoM Consumer Sentiment", T(2026,12,18,15,0), "55.8"), ("Revised UoM Inflation Expectations", T(2026,12,18,15,0), ""), ("Crude Oil Inventories", T(2026,12,30,15,30), "0.5M"))]
extras.apply_actuals(ev, now, c, fetch_umich_fn=lambda: c._http_get(indicators.UMICH_URL, 25).decode("utf-8", "replace"), fetch_vintage_fn=lambda s, r, d: extras.fetch_gdp_vintage(now, c, s, r, d), window_h=24*40)
for e in ev: print("OUT", e["title"], "|", e.get("actual"), "|", e.get("actual_source"), "|", (e.get("actual_note") or "")[:200])
p = c._http_get(indicators.UMICH_URL, 25).decode("utf-8", "replace")
t = indicators._plain_text(p)
for m in re.finditer(r"(?i)year-ahead|inflation", t): print("OUT txt", t[max(0, m.start()-120):m.start()+260])
print("OUT links", [l for l in re.findall(r'href="([^"]+)"', p)][:60])
import os, json, urllib.parse
def q(path, **k): 
    try: return json.loads(c._http_get("https://api.stlouisfed.org/fred/" + path + "?" + urllib.parse.urlencode(dict(k, api_key=os.environ["FRED_API_KEY"], file_type="json")), 20))
    except Exception as x: return type(x).__name__
print("OUT gdpmeta", str(q("series", series_id="A191RL1Q225SBEA"))[:700])
print("OUT gdpc1", str(q("series", series_id="GDPC1"))[:500])
print("OUT gdprel", str(q("release/dates", release_id=53, sort_order="desc", limit=4))[:500])
print("OUT gdpc1obs", str(q("series/observations", series_id="GDPC1", observation_start="2026-04-01", realtime_start="2026-11-20", realtime_end="9999-12-31"))[-700:])
