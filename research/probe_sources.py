import sys, io, contextlib; sys.path.insert(0, ".")
from datetime import datetime, timezone
import backup, collector as c, macro, runner, watch, json
now = datetime.now(timezone.utc); st = {}
ok, pr = c.fetch_prices(now); print("OUT yahoo", len(ok), pr[:3])
backup.remember(st, ok, now); backup.remember_proxies(st, now)
import time; t=time.time(); px, probs = {}, []
backup.BUDGET_S = 400
with contextlib.redirect_stdout(io.StringIO()) as f: u = backup.fill_prices(px, probs, now, st, c.SYMBOLS)
print("OUT used", u, round(time.time()-t), "s"); print("OUT err", f.getvalue().replace("\n"," | ")[:900]); print("OUT", probs)
for k in c.SYMBOLS:
    a, b = ok.get(k), px.get(k)
    print("OUT", k, a and (round(a["last"],3), round(a["chg1"],2), a["closes"][-1][0]), b and (round(b["last"],3), round(b["chg1"],2), b["closes"][-1][0], b["backup"]))
S = {**c.FRED_SERIES, **macro.SERIES}; r, p = c.fetch_fred(now, 800, S); g = {}
print("OUT fred alt", backup.fill_fred(g, S, now, []))
for k, v in g.items(): print("OUT", k, r.get(k, [None])[-1], v[-1], len(v))
def dead(): raise OSError("x")
for q in (runner.NEWS_QUERY, runner.MARKET_QUERY, runner.FED_QUERY): print("OUT N", [i.findtext("title")[:60] for i in backup.news_root(q, dead).iter("item")][:5])
