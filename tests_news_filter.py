"""فلتر الأخبار: عناوين حقيقية وصلت في 27–29/12/2026."""
import sys
from datetime import datetime, timedelta, timezone

import news_filter as nf
import runner

BAD = [("es", "macro", "The cosmic microwave background and inflation", "ESA"), ("es", "policy", "Zero tariffs boost African exports", "China Daily"),
       ("es", "policy", "How Chinese Carmakers Are Avoiding Europe’s Tariffs: Building EVs in Spain", "WSJ"),
       ("es", "fed", "BYU football hires former Michigan, Utah assistant Lewis Powell to defensive staff", "KSL Sports"),
       ("es", "fed", "Homer Electric proposes 3% rate hike", "Homer News"), ("es", "fed", "Unitized Group Rations keep warfighters fed", "X"),
       ("es", "fed", "Glen Powell Spends Christmas with Girlfriend", "People.com"), ("es", "stocks", "North Korea’s Hackers Used American AI to Steal Faces", "WSJ"),
       ("es", "policy", "Chicago City Council again fails to pass budget with government shutdown a day away", "CBS News"),
       ("es", "macro", "Brazil's Treasury sees debt-to-GDP ratio rising through 2031", "Reuters"),
       ("oil", "main", "Major traffic changes coming to Brent Spence Bridge corridor", "WCPO"), ("oil", "main", "Efficient separation of coal-based crude phenol", "X"),
       ("gold", "main", "Gold Rate Today In Patna: Check 24K, 22K, 18K Prices", "X"), ("btc", "main", "BTC price at 8 PM EST on Dec 28, 2026", "Robinhood"),
       ("eurnzd", "main", "Cops accidentally kick Kiwi staffer out of the MCG", "Fox Sports"), ("eurnzd", "main", "Convert 1 NZD (New Zealand Dollar) to ETH (Ethereum)", "X"),
       ("eurgbp", "main", "Egyptian pound poised for recovery during 2027", "X"), ("eurgbp", "main", "825 Pound Vehicle Tax 2027", "X"),
       ("eurjpy", "main", "Kyoto’s Average Hotel Room Rate Hit a Record 32,753 Yen in November", "X"), ("eurusd", "main", "Dollar Holds Steady in Cuba's Informal Market While Euro Dips", "X")]
GOOD = [("es", "fed", "Gold slides over 1% as strong dollar, Fed hike bets weigh", "Reuters"), ("es", "fed", "Trump and Federal Reserve set for confrontation in 2027", "The Hill"),
        ("es", "stocks", "Wall Street ends lower as Cuba attack dampens risk appetite", "Reuters"), ("es", "policy", "Debt Ceiling Fight Awaits Democrats and White House Next Year", "X"),
        ("es", "macro", "Gasoline tempers monthly US PCE inflation, but price pressures remain elevated", "Reuters"), ("es", "macro", "Jobs report shows hiring accelerated in October", "ABC"),
        ("es", "geo", "Trump lets chip export bill become law despite Taiwan risk", "X"), ("nq", "main", "Stocks Retreat on China Chip Curbs and Cuba Airstrike", "X"),
        ("gold", "main", "Gold drops 1% as Fed rate-hike bets, firm dollar weigh", "Reuters"), ("oil", "main", "Brent falls to $90.67 as US-Iran talks loom", "X"),
        ("oil", "opec", "Tanker struck by unknown projectile in Strait of Hormuz: UKMTO", "X"), ("btc", "main", "Bitcoin Price Slides To $47,646 After Cuba Strike", "X"),
        ("eurusd", "main", "Euro Faces Worst Annual Decline Against Dollar Since 2015", "X"), ("eurjpy", "main", "Yen Slides to Weakest Since July in Thin Holiday Trading", "Bloomberg"),
        ("eurgbp", "main", "Sterling slips as dollar firms ahead of Fed minutes", "X"), ("eurnzd", "main", "RBNZ Hike Triggers New Zealand Dollar Short Squeeze", "X"),
        ("eurnzd", "central", "New ECB president faces ‘baptism of fire’ over public debt and inflation", "FT")]
e = [("مرّ وهو غير مناسب", x) for x in BAD if nf.ok(*x)] + [("حُذف وهو مناسب", x) for x in GOOD if not nf.ok(*x)]
assert not e, e
assert nf.similar("Trump calls Fed ‘most dangerous enemy’ of the U.S.", "Trump calls Federal Reserve America’s ‘Most Dangerous Enemy’")
assert not nf.similar("Oil Rises After U.S. Strike on Cuba", "Gold drops 1% as Fed rate-hike bets, firm dollar weigh")
now = datetime(2026, 12, 29, tzinfo=timezone.utc)
rows = [(now - timedelta(hours=i), t, s) for i, (_, _, t, s) in enumerate(BAD[3:7] + GOOD[:2])]
d, f = runner.fetch_week_news(now, "es", lambda n, q: rows if "FOMC" in q else [])
assert [i["title"] for i in d["fed"]["items"]] == [GOOD[0][2], GOOD[1][2]] and not f
n_ = []
def flaky(n, q):
    n_.append(q)
    if n_.count(q) == 1:
        raise OSError
    return rows if "FOMC" in q else []
assert runner.fetch_week_news(now, "es", flaky) == (d, [])
assert nf.ok("es", "policy", "Trump could hike tariffs on Canadian vehicles and auto parts to 50% on Jan. 1", "CNBC")
import assets  # noqa: E402
allt = {**runner.ASSET_NEWS, **assets.NEWS}
miss = [f"{a}/{t[0]}" for a, ts in allt.items() for t in ts if not nf.rule(a, t[0])]
assert not miss, miss
c = nf.clean({"main": {"label": "x", "items": [{"title": BAD[14][2], "src": "Fox Sports"}, {"title": GOOD[15][2], "src": "X"}]}}, "eurnzd")
assert [i["title"] for i in c["main"]["items"]] == [GOOD[15][2]]
print("نجح فلتر الأخبار:", len(BAD), "مستبعدة ·", len(GOOD), "مقبولة")
sys.exit(0)
