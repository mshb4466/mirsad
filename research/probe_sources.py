import sys, io, contextlib, time; sys.path.insert(0, ".")
from datetime import datetime, timezone
import backup, collector as c
now = datetime.now(timezone.utc); st = {}
ok, pr = c.fetch_prices(now); backup.remember(st, ok, now); backup.remember_proxies(st, now)
t=time.time(); px = {}
with contextlib.redirect_stdout(io.StringIO()) as f: backup.fill_prices(px, [], now, st, c.SYMBOLS)
print("OUT", round(time.time()-t), "s", f.getvalue().replace("\n"," | ")[:400])
for k in c.SYMBOLS:
    a, b = ok.get(k), px.get(k)
    print("OUT", k, a and (round(a["last"],3), round(a["chg1"],2)), b and (round(b["last"],3), round(b["chg1"],2), b["closes"][-1][0], b["backup"]))
