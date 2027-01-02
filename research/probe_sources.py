import sys, json; sys.path.insert(0, ".")
from datetime import datetime, timezone
import deep, inside, collector as c
now = datetime.now(timezone.utc); st = json.load(open("state.json")); st.pop("deep", None)
r = deep.get(st, now, st["inside"]["v"], c.fetch_fred)
print("OUT J", json.dumps(r, ensure_ascii=False))
print("OUT D", deep.drains(now.date(), now.date().replace(month=2, day=28)), len(st["deep"].get("coth") or {}))
print("OUT W", [(d, deep.why(st, d, x)) for d, x in (("2026-12-29", -.18), ("2026-12-30", -.93), ("2026-12-31", -.73))])
