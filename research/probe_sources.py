import sys, json; sys.path.insert(0, ".")
from datetime import datetime, timezone
import inside, collector as c
d, p = c.fetch_fred(datetime.now(timezone.utc), 800, inside.SERIES)
print("OUT P", p)
print("OUT J", json.dumps(inside.build(d), ensure_ascii=False))
print("OUT R", {k: [(x, v) for x, v in d[k][-14:]] for k in ("cpi", "un", "part")})
