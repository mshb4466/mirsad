import sys, json; sys.path.insert(0, ".")
from datetime import datetime, timezone
import outlook, collector as c, macro, translate
now = datetime.now(timezone.utc); st = {}
p, _ = c.fetch_prices(now)
J = {"sent": outlook.sentiment(p, "pressure", 3), "fed": outlook.fed(st, now, lambda L: [translate.translate_ar(x) or x for x in L]), "hor": outlook.horizon(st, now, macro.FOMC_DATES, sorted(c.HOLIDAYS))}
print("OUT J", json.dumps(J, ensure_ascii=False))
