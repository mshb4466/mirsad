# -*- coding: utf-8 -*-
"""فحوص المصادر البديلة، ومراقبة المرصاد لنفسه، وتقرير الأسبوع."""
import copy
import json
import os
import tempfile
from datetime import datetime, timedelta, timezone

import backup
import gamma
import watch
import weekly

U = timezone.utc
T = datetime(2027, 1, 5, 16, 0, tzinfo=U)                    # ثلاثاء 11:00 نيويورك
SYM = {"es": "ES=F", "hyg": "HYG", "y10": "^TNX", "dxy": "DX-Y.NYB", "vix3m": "^VIX3M", "dax": "^GDAXI", "nq": "NQ=F"}


def days(n, end, v0=100.0, step=1.0):
    out, d = [], end
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.date().isoformat())
        d -= timedelta(days=1)
    return [(d, v0 + i * step) for i, d in enumerate(reversed(out))]


def xml(real=False):
    p = ""
    for i, (d, _) in enumerate(days(40, T - timedelta(days=1))):
        p += f'<m:properties><d:Id m:type="Edm.Int32">{i}</d:Id><d:NEW_DATE m:type="Edm.DateTime">{d}T00:00:00</d:NEW_DATE>'
        p += f'<d:TC_10YEAR m:type="Edm.Double">{2 + i / 100:.2f}</d:TC_10YEAR>' if real else \
            f'<d:BC_1_5MONTH m:type="Edm.Double">4.42</d:BC_1_5MONTH><d:BC_2YEAR m:type="Edm.Double">4.00</d:BC_2YEAR><d:BC_10YEAR m:type="Edm.Double">{5 + i / 100:.2f}</d:BC_10YEAR>'
        p += "</m:properties>"
    return p.encode()


def web(url, timeout=0):
    if "202702" in url or "202612" in url or "202611" in url or "202610" in url:
        raise OSError("404")
    if "real_yield" in url:
        return xml(True)
    if "treasury" in url:
        return xml()
    if "VIX3M" in url:
        return ("DATE,OPEN,HIGH,LOW,CLOSE\n" + "\n".join(f"{d[5:7]}/{d[8:]}/{d[:4]},1,1,1,{v}" for d, v in days(20, T))).encode()
    if "frankfurter" in url:
        return json.dumps({"rates": {d: {"EUR": .94473, "JPY": 162.6, "GBP": .78696, "CAD": 1.4434, "SEK": 10.607, "CHF": .87} for d, _ in days(20, T)}}).encode()
    for s, px in (("SPY", 606.0), ("HYG", 81.0)):
        if f"/{s}.json" in url:
            return json.dumps({"data": {"current_price": px, "last_trade_time": "2027-01-05T10:45:00", "options": []}}).encode()
    raise OSError("down")


def test_backup_prices():
    st = {}
    y = T - timedelta(days=1)
    es, hyg = days(30, y, 5900, 2), days(30, y, 70, .3)
    backup.remember(st, {"es": {"closes": es}, "hyg": {"closes": hyg}}, y)
    assert backup.recall(st, "es") == [(d, round(v, 2)) for d, v in es]
    backup.remember_proxies(st, y, fetch=lambda s: days(20, y, 581, 1) if s == "SPY" else [])
    px, probs = {}, []
    used = backup.fill_prices(px, probs, T, st, SYM, get=web)
    assert px["es"]["last"] == es[-1][1] * 606 / 600 and px["es"]["closes"][-1][0] == "2027-01-05" and px["es"]["backup"] == "cboe"
    assert abs(px["es"]["chg1"] - 1.0) < 1e-9 and abs(px["hyg"]["last"] - 81) < 1e-9
    assert abs(px["y10"]["last"] - 5.39) < 1e-9 and px["y10"]["backup"] == "ust" and px["vix3m"]["backup"] == "cboe"
    assert 105 < px["dxy"]["last"] < 109 and "dax" not in px and "nq" not in px, "ما لا بديل له يبقى مفقوداً ولا يُخترع"
    assert all(p.startswith("أسعار من مصدر بديل") for p in probs) and set(used) == {"cboe", "ust", "ecb"}


def test_backup_never_touches_good_and_refuses_gaps():
    good = {"es": {"closes": days(30, T), "last": 1}}
    px = copy.deepcopy(good)
    backup.fill_prices(px, [], T, {}, {"es": "ES=F"}, get=lambda *a: 1 / 0)
    assert px == good
    old = days(10, T - timedelta(days=9))
    assert backup.item("X", old + [("2027-01-05", 1.0)], "cboe", T.date()) is None, "انقطاع طويل: لا تغيّر يومي كاذب"
    assert backup.item("X", old, "cboe", T.date()) is None


def test_backup_fred():
    got, probs = {"hy": [1]}, []
    done = backup.fill_fred(got, {"y2": "DGS2", "t10y2y": "T10Y2Y", "real": "DFII10", "bei10": "T10YIE", "hy": "BAMLH0A0HYM2", "x": "UNRATE"}, T, probs, get=web, old={"y2": [("2020-01-01", 1.5)]})
    assert set(done) == {"y2", "t10y2y", "real", "bei10"} and got["hy"] == [1] and "x" not in got
    assert got["y2"][0] == ("2020-01-01", 1.5) and got["y2"][-1][1] == 4.0 and got["t10y2y"][-1][1] == 1.39 and got["bei10"][-1][1] == 3.0


def test_backup_news():
    q = '(Fed OR "Jerome Powell" OR oil) (rate OR inflation) when:1d -football'
    assert backup.matches("Fed holds rate steady", q) and not backup.matches("Fed holds steady", q) and not backup.matches("Federated rate", q)
    backup._feeds.clear()
    rss = b"<rss><item><title>Fed sees inflation</title><pubDate>Tue, 05 Jan 2027 15:00:00 GMT</pubDate></item><item><title>Cats</title></item></rss>"
    r = backup.news_root(q, lambda: 1 / 0, get=lambda *a: rss)
    assert [i.findtext("title") for i in r.iter("item")] == ["Fed sees inflation"] * 4 and backup.news_used()
    backup._feeds.clear()
    assert backup.news_root(q, lambda: "أصلي") == "أصلي" and backup.news_root(q, lambda: "أصلي") and not backup.news_used()
    backup.news_root(q, lambda: 1 / 0, get=lambda *a: rss)
    assert not backup.news_used(), "تعثّر طلب من ثلاثة ليس عطلاً"
    backup._feeds.clear()
    try:
        backup.news_root(q, lambda: 1 / 0, get=lambda *a: 1 / 0)
        raise SystemExit("كان يجب أن يرفع")
    except ZeroDivisionError:
        backup._feeds.clear()


def rep(**k):
    return dict({"problems": [], "news": {"fed": ["x"]}}, **k)


def root(age):
    d = tempfile.mkdtemp()
    os.makedirs(d + "/gamma")
    at = (T - timedelta(minutes=age)).isoformat()
    json.dump({"snapshot_utc": at}, open(d + "/gamma/latest.json", "w"))
    open(d + "/gamma/levels_es.csv", "w").write(f"asof_utc,{at},basis,48\n")
    json.dump({"sources": {"gamma_eurusd": {"ok": False}, "gamma_nq": {"ok": True}, "ez2": {"ok": True}}}, open(d + "/assets_state.json", "w"))
    return d


def test_watch_flow():
    intr, st, ev = {"es": [(T - timedelta(minutes=10), 1)]}, {}, [1]
    rows = watch.checks(T, rep(), ev, intr, st, root(20))
    assert all(r["ok"] for r in rows) and {"live", "gamma", "levels", "prices", "fred", "calendar", "news"} <= {r["key"] for r in rows}, rows
    assert watch.update(st, rows, T) == ([], [])
    bad = watch.checks(T, rep(), ev, intr, st, root(120))
    v, m = watch.update(st, bad, T)
    assert not v and not m, "فحص واحد لا يكفي للرسالة"
    v, m = watch.update(st, bad, T + timedelta(minutes=15))
    assert len(m) == 1 and "مصادر توقفت" in m[0] and "خريطة الغاما" in m[0] and {x["key"] for x in v} == {"gamma", "levels"}
    assert watch.update(st, bad, T + timedelta(minutes=30))[1] == [], "لا تكرار"
    off = [r for r in bad if r["key"] not in ("gamma", "levels")]
    assert len(watch.update(st, off, T + timedelta(hours=8))[0]) == 2, "خارج وقت الفحص يبقى العطل معروضاً"
    assert watch.update(st, rows, T + timedelta(hours=20))[1] == []
    v, m = watch.update(st, rows, T + timedelta(hours=20, minutes=15))
    assert not v and len(m) == 1 and m[0].startswith("🟢") and st["watch"] == {}


def test_watch_rules():
    R = lambda p, st=None, **k: {r["key"]: r for r in watch.checks(T, rep(problems=p, **k), [1], {"es": []}, st or {}, root(5))}
    assert not R([])["live"]["ok"]
    assert R(["تعذّر جلب dax (^GDAXI): x"])["prices"]["ok"] and not R(["تعذّر جلب es (ES=F): x"])["prices"]["ok"]
    x = R([f"تعذّر جلب k{i} (S): x" for i in range(12)] + ["أسعار من مصدر بديل (CBOE) لـ 9 رمزاً"])["prices"]
    assert not x["ok"] and "CBOE" in x["backup"]
    assert not R([], {"fred_stale": {"n": 3}})["fred"]["ok"] and not R([], news=None)["news"]["ok"]
    assert not watch.futures_open(datetime(2027, 1, 2, 16, tzinfo=U)) and not watch.futures_open(datetime(2027, 1, 1, 16, tzinfo=U))
    assert watch.futures_open(datetime(2027, 1, 4, 1, tzinfo=U)) and not watch.futures_open(datetime(2027, 1, 5, 22, 30, tzinfo=U))
    assert not watch.gamma_window(datetime(2027, 1, 5, 14, 40, tzinfo=U)) and not watch.gamma_window(datetime(2027, 1, 1, 16, tzinfo=U))


def test_runner_alive():
    d = root(5)
    w = lambda m: json.dump({"last_run_ok": {"at": (T - timedelta(minutes=m)).isoformat()}}, open(d + "/state.json", "w"))
    w(10)
    assert watch.runner_alive(T, d) is None
    w(100)
    assert watch.runner_alive(T, d).startswith("🔴") and watch.runner_alive(T, d) is None
    w(5)
    assert watch.runner_alive(T, d).startswith("🟢") and watch.runner_alive(T, d) is None


def test_saved_basis():
    p = {"es": {"basis": 48.07, "ref_time_utc": (T - timedelta(hours=20)).isoformat(), "mode": "live"}}
    b = gamma.saved_basis(p, T)
    assert b["basis"] == 48.07 and b["saved"] and b["mode"] == "close" and b["ref_gap_min"] == 1200
    assert gamma.saved_basis(p, T + timedelta(days=5)) is None and gamma.saved_basis({}, T) is None
    m = datetime(2027, 3, 16, 16, tzinfo=U)
    assert gamma.saved_basis({"es": {"basis": 1, "ref_time_utc": (m - timedelta(days=1)).isoformat()}}, m) is None


def test_context():
    sent, ups, st = [], [], {}

    def tg(m, b, t):
        sent.append((m, b))
        return {"result": ups}
    at = datetime(2027, 1, 5, 14, 0, tzinfo=U)               # 17:00 بغداد
    go = lambda t: weekly.context(st, t, tg, "tok", "7")
    go(at - timedelta(minutes=5))
    assert not sent, "لا سؤال قبل الخامسة"
    go(at)
    assert sent[0][0] == "sendMessage" and len(sent[0][1]["reply_markup"]["inline_keyboard"][0]) == 3
    ups[:] = [{"update_id": 5, "callback_query": {"data": "ctx|2027-01-05|support", "message": {"chat": {"id": 99}}}}]
    go(at + timedelta(minutes=15))
    assert not st["ctx"]["days"], "محادثة غريبة لا تُقبل"
    ups[:] = [{"update_id": 6, "callback_query": {"data": "ctx|2027-01-05|pressure", "message": {"chat": {"id": 7}}}}]
    go(at + timedelta(minutes=30))
    mark = st["ctx"]["days"]["2027-01-05"]
    assert "pressure" not in json.dumps(st) and weekly.unseal("2027-01-05", mark, "tok") == "pressure" and weekly.unseal("2027-01-05", mark, "x") is None
    assert st["ctx"]["offset"] == 7 and "سُجّل" in sent[-1][1]["text"]
    ups[:] = [{"update_id": 8, "message": {"chat": {"id": 7}, "date": int(at.timestamp()), "text": "صاعد"}}]
    go(at + timedelta(minutes=45))
    assert weekly.unseal("2027-01-05", st["ctx"]["days"]["2027-01-05"], "tok") == "support"
    n = len(sent)
    go(datetime(2027, 1, 5, 16, tzinfo=U))
    go(datetime(2027, 1, 9, 13, tzinfo=U))
    assert len(sent) == n, "بعد الافتتاح والعطلة لا شيء"


def row(d, chg, top="pressure", tr="ok", res="none"):
    return {"date": d, "chg_pct": str(chg), "result": res, "top_name": "الائتمان", "top_said": top, "top_result": tr}


def test_weekly():
    rows = [row("2026-12-31", -.73, "support", "wrong"), row("2027-01-04", -.9), row("2027-01-05", .8, "pressure", "wrong"), row("2027-01-08", .1, "pressure", "flat")]
    from datetime import date
    m = weekly.report(rows, {"2027-01-04": "pressure", "2027-01-05": "support", "2026-12-31": "pressure"}, date(2027, 1, 8))
    wk, al = m.split("منذ بداية السجل")
    assert "العامل الأول: 1 صح من 2" in wk and "سياقك: 2 صح من 2" in wk and "اختلفتما في 1 يوم: الأقرب للسوق أنت 1، العامل الأول 0" in wk, m
    assert "اختلفتما في 2 يوم: الأقرب للسوق أنت 2" in al and "سياقك: لم يُسجَّل" in wk and "السجل قصير" in al
    assert weekly.report(rows, {}, date(2027, 1, 22)) is None
    due = lambda t, st=None, r=rows: weekly.due(st or {}, t, r)
    assert due(datetime(2027, 1, 8, 20, 30, tzinfo=U)) is None and str(due(datetime(2027, 1, 8, 21, 15, tzinfo=U))) == "2027-01-08"
    assert due(datetime(2027, 1, 8, 21, 15, tzinfo=U), r=rows[:-1]) is None and due(datetime(2027, 1, 8, 23, 15, tzinfo=U), r=rows[:-1])
    assert due(datetime(2027, 1, 8, 21, 15, tzinfo=U), {"weekly_sent": "2027-01-08"}) is None and due(datetime(2027, 1, 6, 23, tzinfo=U)) is None
    assert str(weekly.last_day(date(2026, 12, 30))) == "2026-12-31" and due(datetime(2027, 1, 10, 16, tzinfo=U)) is None
    out, st = [], {}
    import daylog
    import csv
    p = tempfile.mktemp()
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, daylog.COLS, restval="")
        w.writeheader(), w.writerows(rows)
    t = datetime(2027, 1, 8, 21, 15, tzinfo=U)
    assert weekly.run(st, t, out.append, p, "tok") and not weekly.run(st, t, out.append, p, "tok") and len(out) == 1


if __name__ == "__main__":
    fs = [v for k, v in list(globals().items()) if k.startswith("test_")]
    for f in fs:
        f()
        print("✔", f.__name__)
    print(f"نجحت {len(fs)} فحوص")
