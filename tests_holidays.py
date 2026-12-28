# -*- coding: utf-8 -*-
"""عطل البنوك: التواريخ، الأصول المتأثرة، وتوقيت العودة بتوقيت بغداد."""
from datetime import date, datetime, timedelta, timezone

import collector as c
import holidays as H
import macro

for t in [*H.BANK.values(), H.MARKET_ONLY]:
    assert all(date.fromisoformat(d).weekday() < 5 for d in t)
y27 = {d for d in c.HOLIDAYS if d > "2027"}
assert y27 == ({d for d in H.BANK["US"] if d > "2027"} - H.STOCKS_OPEN) | set(H.MARKET_ONLY) and len(y27) == 10
f27 = [d for d in macro.FOMC_DATES if d > "2027"]
assert f27 == sorted(f27) and len(f27) == 7 and all(date.fromisoformat(d).weekday() == 2 for d in f27)
now = datetime(2026, 12, 28, 14, tzinfo=timezone.utc)
g = {a: [x["date"] for x in H.upcoming(a, now)] for a in H.ASSET}
assert g["es"] == ["2027-01-01"] and g["eurgbp"][0] == g["eurnzd"][0] == g["gold"][0] == "2026-12-28" and g["eurjpy"][0] == "2026-12-31" and g["eurusd"] == ["2027-01-01"]
assert "الاثنين 02:00" in H.entry("es", "2027-01-01")["text"] and "الاثنين 01:00" in H.entry("oil", "2027-03-26")["text"]
assert "21:00 وتعود الثلاثاء 02:00" in H.entry("es", "2027-01-18")["text"] and "البورصة مفتوحة" in H.entry("es", "2027-10-11")["text"]
assert H.entry("eurusd", "2027-06-18") is None and H.entry("es", "2027-03-29") is None
for a in H.ASSET:
    for i in range(400):
        x = H.entry(a, (date(2026, 12, 28) + timedelta(days=i)).isoformat())
        assert x is None or all(x.values())
print("✅ عطل البنوك")
