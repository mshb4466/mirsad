# -*- coding: utf-8 -*-
"""فحوص داخل الأرقام."""
from datetime import datetime, timedelta, timezone

import inside


def m(vals, end=(2026, 11)):
    n = len(vals)
    from datetime import date
    return [(inside._back(date(*end, 1), n - 1 - i).isoformat(), v) for i, v in enumerate(vals)]


def test_months():
    r = [x for x in m([100, 101, 102, 103]) if x[0] != "2026-10-01"]
    assert inside.mm(r) is None, "شهر لم يُنشر لا يُستبدل بما قبله"
    assert abs(inside.mm(m([100, 101])) - 1) < 1e-9


def test_jobs():
    d = dict(nfp=m([100, 94]), priv=m([80, 86]), gov=m([20, 8]), un=m([4.1, 4.0]), part=m([61.9, 61.8]), hours=m([34.4, 34.4]))
    s = inside.jobs(d)
    assert "ليس قوة" in s["read"] and s["rows"][0]["v"] == "-6 ألف" and s["rows"][3]["t"] == 1
    d["part"] = m([61.8, 61.9])
    assert "تحسّن حقيقي" in inside.jobs(d)["read"]
    d["un"] = m([4.0, 4.1])
    assert "أخف مما يبدو" in inside.jobs(d)["read"]


def test_inflation_gdp_retail_yields():
    f = lambda a, b: m([100 + i * .2 for i in range(13)] + [b / a * (100 + 12 * .2)])
    s = inside.inflation(dict(cpi=f(1, 1), core=f(1, 1.002), shelter=f(1, 1.004), serv=f(1, 1.003), goods=f(1, .999), energy=f(1, .95), food=f(1, 1.005)))
    assert "السكن والخدمات" in s["read"] and "خفّضت" in s["read"] and {r["n"]: r["t"] for r in s["rows"]}["السكن"] == -1
    g = {k: [("2026-07-01", v)] for k, v in dict(g=4.3, g_c=2.6, g_f=2.0, g_i=1.8, g_g=.9, g_x=-3.1).items()}
    assert "له أساس" in inside.gdp(g)["read"] and "المخزون وحده" in inside.gdp(g)["read"]
    g["g_x"] = [("2026-04-01", 1)]
    assert inside.gdp(g) is None, "أرباع مختلفة لا تُخلط"
    r = inside.retail(dict(rs=m([1000, 1000, 1000]), rs_a=m([200, 200, 200]), rs_g=m([100, 100, 90]), rs_b=m([50] * 3), rs_f=m([50] * 3)))
    assert r["rows"][1]["v"] == "+1.7%" and "أقوى من العنوان" in r["read"]
    day = lambda a, b: [(f"2026-12-{i:02d}", a if i < 20 else b) for i in range(15, 21)]
    y = inside.yields(dict(y10=day(5, 5.2), real=day(2.8, 3.0), be=day(2.2, 2.2)))
    assert "العائد الحقيقي" in y["read"] and y["rows"][1]["t"] == -1


def test_get():
    st, now = {}, datetime(2027, 1, 2, tzinfo=timezone.utc)
    old = inside.build
    try:
        inside.build = lambda d: [{"key": i} for i in range(6)]
        assert len(inside.get(st, now, lambda *a: ({}, []))) == 6
        assert len(inside.get(st, now + timedelta(hours=1), lambda *a: 1 / 0)) == 6
        assert len(inside.get(st, now + timedelta(days=2), lambda *a: 1 / 0)) == 6 and inside.get(st, now + timedelta(days=9), lambda *a: 1 / 0) == []
    finally:
        inside.build = old


if __name__ == "__main__":
    fs = [v for k, v in list(globals().items()) if k.startswith("test_")]
    for f in fs:
        f()
        print("✔", f.__name__)
    print(f"نجحت {len(fs)} فحوص")
