# -*- coding: utf-8 -*-
"""فحوص بقية مفاهيم الكتاب."""
from datetime import date, datetime, timedelta, timezone

import deep as p
import inside as I
from tests_inside import m

T = datetime(2027, 1, 4, tzinfo=timezone.utc)


def test_sectors():
    r = lambda g: [(f"2026-12-{20 + i}", 100 * (1 + g * (i == 9) / 100)) for i in range(10)]
    px = {"SPY": r(1)}
    for s, (_, k) in p.SECT.items():
        px[s] = r(3 if k > 0 else -1)
    x = p.sectors(px)
    assert "المخاطرة" in x["read"] and x["rows"][0]["t"] == 1 and len(x["rows"]) == 5
    for s, (_, k) in p.SECT.items():
        px[s] = r(-1 if k < 0 else -3)
    assert "الدفاعية أقل نزولاً" in p.sectors(px)["read"] and "خلاف" in p.sectors(px)["read"]
    assert p.sectors({"SPY": r(1)}) is None


def test_cot():
    h = {(date(2024, 1, 2) + timedelta(weeks=i)).isoformat(): [float(i % 50), 10.0 + i % 7] for i in range(150)}
    last = {"date": "2026-12-28", "oi": 1000, "lev_long": 0, "lev_short": 400, "am_long": 130, "am_short": 0}
    x = p.cot_extreme(h, last, T)
    assert "أقصى بيع" in x["read"] and "انتقال" not in x["read"] and "تطرّف بيع" in x["rows"][0]["v"]
    assert "انتقال العقود" in p.cot_extreme(h, last, datetime(2027, 3, 17, tzinfo=timezone.utc))["read"]
    assert p.cot_extreme({}, last, T) is None


def test_numbers():
    f = lambda a3, n=14: m([100.0] * (n - 1) + [100 * (1 + a3 / 100) ** .25])
    w = lambda y: m([100.0] * 13 + [100 + y])
    d = dict(rpce=f(4), wage=w(4.5), energy=f(1), food=f(1), core=w(3))
    assert "الطلب" in p.cause(d)["read"]
    d.update(rpce=f(1), wage=w(3), energy=f(20))
    assert "نقص العرض" in p.cause(d)["read"] and "ضعيف أصلاً" in p.cause(d)["read"]
    q = p.qavg(m([100, 100, 100, 99, 99, 101.97], (2026, 12)))
    assert abs(q + .01) < .005, "مثال الكتاب 38.1"
    assert "ارتداد لا نمو" in p.rebound(3, q)
    assert p.qavg(m([1, 1, 1], (2026, 12))) is None
    new, old = m([100, 110, 130, 160]), m([100, 110, 135], (2026, 10))
    assert p.revisions(new, old) == [("تشرين الأول", -5), ("أيلول", 0)]


def test_drains_lesson():
    r = p.drains(date(2027, 1, 2), date(2027, 2, 28))
    assert [x[0] for x in r] == ["2027-01-15", "2027-02-01", "2027-02-16"] and "ضرائب" in r[0][1]
    assert p.drains(date(2027, 12, 10), date(2027, 12, 20))[0][0] == "2027-12-15"
    assert "صمد" in p.lesson([("ok", "x", None)]) and "العوائد صعدت" in p.lesson([("wrong", "x", ("العوائد صعدت", "y10"))]) and "خفّض الثقة" in p.lesson([("wrong", "x", None)]) and p.lesson([]) == ""
    import backup
    ds = [(date(2026, 12, 1) + timedelta(days=i)).isoformat() for i in range(25)]
    st = {}
    backup.remember(st, {"y10": {"closes": [(x, 4 + (i % 2) * .01 + (.2 if i == 24 else 0)) for i, x in enumerate(ds)]}}, T)
    assert p.why(st, ds[-1], -1)[0] == "العوائد صعدت" and p.why(st, ds[-1], 1) is None


def test_get_soft():
    st = {"cot_last": None}
    base = [{"key": "jobs", "title": "t", "when": "", "rows": [], "read": "x."}]
    assert p.get(st, T, base, lambda *a: 1 / 0, closes=lambda s: 1 / 0, key="") == base
    assert "sect" not in base[0]


if __name__ == "__main__":
    p.cot_hist = lambda now: {}
    fs = [v for k, v in list(globals().items()) if k.startswith("test_")]
    for f in fs:
        f()
        print("✔", f.__name__)
    print(f"نجحت {len(fs)} فحوص")
