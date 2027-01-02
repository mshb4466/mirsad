import sys; sys.path.insert(0, ".")
import gamma
for s in ("_SPX","SPY","_VIX"):
    try:
        raw, m = gamma.fetch("https://cdn.cboe.com/api/global/delayed_quotes/options/%s.json" % s, tries=1)
        print("OUT", s, raw.get("timestamp"), {k: v for k, v in raw["data"].items() if k != "options"})
    except Exception as e: print("OUT", s, type(e).__name__, e)
