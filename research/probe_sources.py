import sys; sys.path.insert(0, ".")
from datetime import datetime, timezone
import gamma, futq, runner, assets, auction
now = datetime.now(timezone.utc)
print("OUT basis", now, gamma.es_basis())
for k in ("nq", "gold", "oil"):
    try:
        g = assets.fetch_gamma_etf(k, now); print("OUT", k, {x: g.get(x) for x in ("ok", "spot", "flip", "call_wall", "put_wall", "ratio", "at", "regime")})
    except Exception as x: print("OUT", k, type(x).__name__, x)
i = runner.fetch_intraday(now); print("OUT intraday", {k: (len(v), str(v[-1][0]), round(v[-1][1], 2)) for k, v in i.items() if k != "_vol" and v}, [k for k, v in i.items() if not v])
b = runner.fetch_es5m(now); print("OUT es5m", len(b), b[-1]); print("OUT ctx", {k: v for k, v in (auction.context(b, now) or {}).items() if k in ("position", "prior", "proxy", "location")})
