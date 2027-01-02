# -*- coding: utf-8 -*-
"""فحوص عمر الرأي والبديل والمعنويات والبيان والأفق."""
from datetime import date, datetime, timedelta, timezone

import outlook as o

T = datetime(2027, 1, 4, 15, tzinfo=timezone.utc)
B = lambda k, s: {"available": True, "key": k, "score": s, "components": [{"name": "الائتمان (فروق)", "tone": "pressure", "contribution": -.3}, {"name": "السيولة", "tone": "support", "contribution": .1}]}


def test_life_alt():
    st = {}
    assert o.life(st, B("pressure", -.3), T) is None
    assert o.life(st, B("pressure", -.5), T + timedelta(days=1))["key"] == "up"
    x = o.life(st, B("pressure", -.5), T + timedelta(days=2))
    assert x["key"] == "same" and x["days"] == 3
    assert o.life(st, B("neutral", 0), T + timedelta(days=3))["text"] == "الرأي السابق انتهى"
    assert o.life(st, B("neutral", .15), T + timedelta(days=4))["key"] == "same"
    assert o.life({}, {"available": False}, T) is None
    assert o.alternative(B("pressure", -.5)) == "ينقلب صعوداً إذا تراجع أثر الائتمان وقاد السيولة"
    assert o.alternative(B("neutral", 0)).startswith("يميل صعوداً إذا غلب السيولة") and o.alternative({}) is None


def test_sentiment():
    def s(mv):
        c = [100 + (i % 2) for i in range(25)]
        return {"closes": [(str(i), v) for i, v in enumerate(c + [c[-1] * (1 + mv)])], "last": 15}
    p = {k: s(.06) for k in ("es", "nq", "hyg", "xlf", "rsp")}
    p.update(spy=s(.02), ief=s(0), vix=s(-.2), dxy=s(-.03), vix3m={"last": 20}, y10={"closes": [(str(i), 4 - i * .05) for i in range(8)]})
    x = o.sentiment(p, "pressure", 0)
    assert x["level"] == 0 and x["clash"] and "تعارض" in x["agree"]
    assert o.sentiment({}, "pressure") is None


def test_statement():
    page = lambda v, a, extra="": f'<div id="article"><p>approved the following statement for release by a {v} vote: and more words here for length</p><p>The Committee decided to {a} percent, in support of the dual mandate. It keeps ample reserves in the system.</p><p>Activity is strong across the whole economy now. Jobs kept pace with the workforce this year.{extra}</p></div>'
    v0, a, _ = o.statement(page("10 – 2", "maintain the target range for the federal funds rate at 3-3/4 to 4"))
    v1, b, _ = o.statement(page("12-0", "raise the target range for the federal funds rate by 1/4 percentage point to 4 to 4-1/4", " Inflation is elevated today."))
    rem, add = o.compare(a, b)
    assert (v0, v1) == ("10-2", "12-0") and len(rem) == 1 and len(add) == 2 and o.rng(a)[0] == "maintain" and o.rng(b)[0] == "raise"


def test_horizon():
    bea = "<td>January 28</td><td>8:30 AM</td><td>N ews</td><td>GDP (Advance Estimate)</td> <td>January 28</td><td>8:30 AM</td><td>N ews</td><td>Personal Income and Outlays, December</td>"
    cen = "<td>Advance Monthly Sales for Retail and Food Services</td><td>January 15, 2027</td>"
    st = {}
    h = o.horizon(st, T, ["2027-01-27"], ["2027-01-18"], get=lambda u: bea if "bea" in u else cen)
    allr = [(r["d"], r["n"]) for w in h for r in w["rows"]]
    assert ("الأربعاء 27/1", "قرار الفدرالي") in allr and ("الخميس 28/1", "الناتج المحلي (GDP)") in allr and ("الجمعة 15/1", "مبيعات التجزئة") in allr and ("الجمعة 8/1", "الوظائف") in allr
    assert o.bea(bea, date(2027, 12, 1))[0][0] == "2028-01-28"
    k = o.horizon(st, T + timedelta(days=2), [], [], get=lambda u: 1 / 0)
    assert any(r["n"] == "مبيعات التجزئة" for w in k for r in w["rows"]), "عند الفشل تبقى آخر نسخة"


if __name__ == "__main__":
    fs = [v for k, v in list(globals().items()) if k.startswith("test_")]
    for f in fs:
        f()
        print("✔", f.__name__)
    print(f"نجحت {len(fs)} فحوص")
