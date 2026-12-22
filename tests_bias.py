# -*- coding: utf-8 -*-
import bias


def px(key, a, b, n=25):
    step = (b - a) / (n - 1)
    return {key: {"closes": [(f"2026-09-{i+1:02d}", a + step * i) for i in range(n)]}}


def full(lean=0.0, gap=0.0, y=(4.0, 4.0), dxy=(100, 100), oil=(70, 70), liq=0.0, oas=3.2, rk="mixed"):
    p = {}
    for k, v in (("y10", y), ("dxy", dxy), ("oil", oil)):
        p.update(px(k, *v))
    m = {"lean": lean, "label": "x", "gap": {"value": gap, "size": "صغيرة"}, "net_liquidity": {"chg_pct": liq}}
    f = {"hy_oas": [(f"d{i}", oas) for i in range(8)]}
    return m, p, f, {"key": rk, "text": rk}


def test_signs_support_vs_pressure():
    sup = bias.compute(*full(lean=-0.6, gap=-0.4, y=(4.2, 3.9), dxy=(103, 100), oil=(80, 70), liq=2.5, oas=2.8, rk="goldilocks"))
    pre = bias.compute(*full(lean=0.6, gap=0.5, y=(3.9, 4.3), dxy=(100, 103), oil=(70, 82), liq=-2.5, oas=5.0, rk="stagflation"))
    assert sup["available"] and sup["label"] == "داعم" and sup["score"] > 0.25
    assert pre["available"] and pre["label"] == "ضاغط" and pre["score"] < -0.25


def test_each_component_direction():
    args = list(full(lean=0.6, y=(4.0, 4.3), dxy=(100, 103), oil=(70, 80), liq=-3))
    c0 = {x["key"]: x["signal"] for x in bias.compute(*args)["components"]}
    assert c0["oil"] == 0                                  # ارتفاع النفط بلا سبب واضح: مشروط، لا ضغط آلي
    c = {x["key"]: x["signal"] for x in bias.compute(*args, drivers=[{"key": "oil", "cause": "supply"}])["components"]}
    assert c["fed"] < 0 and c["y10"] < 0 and c["dxy"] < 0 and c["oil"] < 0 and c["liq"] < 0


def test_neutral_when_flat():
    b = bias.compute(*full())
    assert b["label"] == "مختلط" and abs(b["score"]) < 0.25


def test_unavailable_when_coverage_low():
    b = bias.compute(None, {}, {"hy_oas": [(f"d{i}", 3.0) for i in range(8)]}, None)
    assert not b["available"] and b["label"] == "غير متاح" and "score" not in b


def test_contributions_sum_to_score_and_missing_listed():
    m, p, f, r = full(lean=0.3, y=(4.0, 4.2))
    p.pop("oil")
    b = bias.compute(m, p, f, r)
    assert abs(sum(c["contribution"] for c in b["components"]) - b["score"]) < 0.02
    assert any("النفط" in x for x in b["missing"])


def test_short_history_not_used():
    assert bias._chg({"dxy": {"closes": [("a", 1), ("b", 2)]}}, "dxy") is None


def test_confirm_yes_no_and_na():
    d_bull = [{"tone": "bull", "strength": 3}, {"tone": "bull", "strength": 2}]
    d_bear = [{"tone": "bear", "strength": 3}]
    sup = bias.compute(*full(lean=-0.6, gap=-0.4, y=(4.2, 3.9), dxy=(103, 100), liq=2.5, oas=2.8, rk="goldilocks"), drivers=d_bull)
    assert sup["confirm"]["key"] == "yes"
    assert bias.compute(*full(lean=-0.6, gap=-0.4, y=(4.2, 3.9), dxy=(103, 100), liq=2.5, oas=2.8, rk="goldilocks"), drivers=d_bear)["confirm"]["key"] == "no"
    assert bias.compute(*full(lean=-0.6, y=(4.2, 3.9)), drivers=[])["confirm"]["key"] == "na"
    assert bias.compute(None, {}, {}, None)["confirm"]["key"] == "na"


def hist_oas(vals):
    return [(f"d{i}", v) for i, v in enumerate(vals)]


def test_lead_driver_reweights_and_names_driver():
    base = bias.compute(*full(lean=0.6, y=(4.0, 4.3), dxy=(100, 103)))
    assert base["lead"] is None
    rel = {"groups": [{"kind": "infl", "importance": 0.9}], "weight": 0.1, "signal": 0.2, "fed_discount": 0.05}
    b = bias.compute(*full(lean=0.6, y=(4.0, 4.3), dxy=(100, 103)), releases=rel)
    assert b["lead"]["key"] == "inflation" and "المحرّك الأساسي الآن: التضخم" in b["why"]
    wb = {c["key"]: c["weight"] for c in base["components"]}
    wl = {c["key"]: c["weight"] for c in b["components"]}
    assert wl["y10"] > wb["y10"] and wl["liq"] < wb["liq"]        # التضخم يرفع العوائد ويخفض السيولة
    credit_lead = bias.compute(*full(lean=0.0, oas=3.2)[:2], {"hy_oas": hist_oas([3.0] * 10 + [3.5])}, {"key": "mixed", "text": "m"})
    assert credit_lead["lead"] and credit_lead["lead"]["key"] == "credit"


def test_yield_rise_from_growth_is_conditional_not_pressure():
    m, p, f, r = full(lean=0.0, y=(4.0, 4.3))
    p.update(px("es", 5000, 5200))                              # الأسهم +4% مع العائد +30bp
    c = {x["key"]: x for x in bias.compute(m, p, f, r)["components"]}
    assert c["y10"]["signal"] == 0 and "نمو" in c["y10"]["note"]


def test_yield_rise_with_dollar_is_policy_pressure_and_unclear_is_halved():
    m, p, f, r = full(lean=0.0, y=(4.0, 4.3), dxy=(100, 103))
    full_sig = {x["key"]: x["signal"] for x in bias.compute(m, p, f, r)["components"]}["y10"]
    m2, p2, f2, r2 = full(lean=0.0, y=(4.0, 4.3))
    half_sig = {x["key"]: x["signal"] for x in bias.compute(m2, p2, f2, r2)["components"]}["y10"]
    assert full_sig < 0 and abs(half_sig - full_sig / 2) < 0.02


def test_dollar_without_rates_support_is_halved():
    m, p, f, r = full(dxy=(100, 102), y=(4.0, 4.0))
    c = {x["key"]: x for x in bias.compute(m, p, f, r)["components"]}["dxy"]
    d = bias._chg(p, "dxy", 20)
    assert abs(c["signal"] - (-d / 3.0) / 2) < 0.02 and "بلا تأييد" in c["note"]


def test_credit_is_read_against_own_history_not_fixed_levels():
    wide = hist_oas([3.0 + 0.01 * i for i in range(200)] + [5.5])        # أعلى من كل تاريخها
    tight = hist_oas([5.5 - 0.01 * i for i in range(200)] + [3.0])        # أدنى من كل تاريخها
    mw = bias.compute(*full()[:2], {"hy_oas": wide}, {"key": "mixed", "text": "m"})
    mt = bias.compute(*full()[:2], {"hy_oas": tight}, {"key": "mixed", "text": "m"})
    sw = {x["key"]: x["signal"] for x in mw["components"]}["credit"]
    st = {x["key"]: x["signal"] for x in mt["components"]}["credit"]
    assert sw < -0.5 and st > 0.4
    short = bias.compute(*full()[:2], {"hy_oas": hist_oas([6.0] * 10)}, {"key": "mixed", "text": "m"})
    cs = {x["key"]: x for x in short["components"]}["credit"]
    assert cs["signal"] == 0 and "قصير" in cs["note"]            # بلا تاريخ كافٍ لا حكم من مستوى ثابت


def test_known_gaps_listed_with_no_free_source():
    g = {x["key"]: x for x in bias.compute(*full())["known_gaps"]}
    assert g["ism_components"]["status"] == "لا يوجد مصدر مجاني" and g["retail_control_group"]["status"] == "لا يوجد مصدر مجاني"
    assert "known_gaps" in bias.compute(None, {}, {}, None)


if __name__ == "__main__":
    n = 0
    for k, v in list(globals().items()):
        if k.startswith("test_"):
            v(); n += 1
    print(f"{n} اختبارات نجحت")
