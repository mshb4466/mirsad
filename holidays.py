# -*- coding: utf-8 -*-
"""
مِرصاد — عطل البنوك وإغلاق السوق لكل أصل، بأسماء جاهزة للعرض. لا يغيّر أي حساب.
المصادر (رُوجعت 28/12/2026): جدول الاحتياطي الفدرالي، عطل TARGET للبنك المركزي الأوروبي، GOV.UK، بنك اليابان، Employment New Zealand، وجدول CME Globex.
تُسجَّل أيام الأسبوع فقط. يُحدَّث الجدول كل سنة؛ وsafety.py ينبّه إن انتهت سنته.
"""
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
BAGHDAD = timezone(timedelta(hours=3))
DAYS = ("الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد")
ADJ = {"US": "الأمريكية", "EU": "الأوروبية", "UK": "البريطانية", "JP": "اليابانية", "NZ": "النيوزيلندية"}

NYD, GF, EM, XM, BX = "رأس السنة", "الجمعة العظيمة", "اثنين الفصح", "عيد الميلاد", "يوم الصناديق"
# عطل البنوك
BANK = {
    "US": {"2027-01-01": NYD, "2027-01-18": "يوم مارتن لوثر كينغ", "2027-02-15": "يوم الرؤساء", "2027-05-31": "يوم الذكرى", "2027-07-05": "عيد الاستقلال",
           "2027-09-06": "عيد العمال", "2027-10-11": "يوم كولومبوس", "2027-11-11": "يوم المحاربين القدامى", "2027-11-25": "عيد الشكر"},
    "EU": {"2027-01-01": NYD, "2027-03-26": GF, "2027-03-29": EM},
    "UK": {"2026-12-28": BX, "2027-01-01": NYD, "2027-03-26": GF, "2027-03-29": EM, "2027-05-03": "عطلة أيار", "2027-05-31": "عطلة الربيع",
           "2027-08-30": "عطلة الصيف", "2027-12-27": XM, "2027-12-28": BX},
    "JP": {"2026-12-31": "عطلة نهاية السنة", "2027-01-01": NYD, "2027-01-11": "يوم بلوغ الرشد", "2027-02-11": "يوم التأسيس", "2027-02-23": "عيد الإمبراطور",
           "2027-03-22": "الاعتدال الربيعي", "2027-04-29": "يوم شووا", "2027-05-03": "يوم الدستور", "2027-05-04": "يوم الخضرة", "2027-05-05": "يوم الطفل",
           "2027-07-19": "يوم البحر", "2027-08-11": "يوم الجبل", "2027-09-20": "يوم المسنين", "2027-09-23": "الاعتدال الخريفي", "2027-10-11": "يوم الرياضة",
           "2027-11-03": "يوم الثقافة", "2027-11-23": "عيد الشكر للعمال", "2027-12-31": "عطلة نهاية السنة"},
    "NZ": {"2026-12-28": BX, "2027-01-01": NYD, "2027-01-04": NYD, "2027-02-08": "يوم وايتانغي", "2027-03-26": GF, "2027-03-29": EM, "2027-04-26": "يوم أنزاك",
           "2027-06-07": "عيد ميلاد الملك", "2027-06-25": "ماتاريكي", "2027-10-25": "عيد العمال", "2027-12-27": XM, "2027-12-28": BX},
}
# أيام تغلق فيها السوق الأمريكية والبنوك مفتوحة
MARKET_ONLY = {"2027-03-26": GF, "2027-06-18": "يوم التحرير (Juneteenth)", "2027-12-24": XM}
CLOSED = {"2027-01-01", "2027-03-26", "2027-12-24"}                     # Globex مغلقة كلياً
STOCKS_OPEN = {"2027-10-11", "2027-11-11"}
ASSET = {"es": ("US",), "nq": ("US",), "gold": ("US", "UK"), "oil": ("US",), "btc": ("US",),
         "eurusd": ("US", "EU"), "eurjpy": ("US", "EU", "JP"), "eurgbp": ("US", "EU", "UK"), "eurnzd": ("US", "EU", "NZ")}
LOW = "السيولة أقل من المعتاد."


def _bgd(d, h, m=0):
    t = datetime(d.year, d.month, d.day, h, m, tzinfo=NY).astimezone(BAGHDAD)
    return DAYS[t.weekday()], t.strftime("%H:%M")


def _reopen(d, closed):
    if closed or d.weekday() == 4:                                       # تعود مساء الأحد 18:00 نيويورك
        return _bgd(d + timedelta(days=(6 - d.weekday()) % 7), 18)
    return _bgd(d, 18)


def _us_text(asset, iso, d):
    if iso in STOCKS_OPEN:
        return "البورصة مفتوحة، لكن " + LOW if asset in ("es", "nq") else LOW
    if asset == "btc":
        return "البيتكوين يُتداول، لكن صناديقه في البورصة مغلقة و" + LOW
    who = "البورصة والعقود الآجلة مغلقة" if asset in ("es", "nq") else "العقود الآجلة مغلقة"
    day, hm = _reopen(d, iso in CLOSED)
    if iso in CLOSED:
        return f"{who}، وتعود {day} {hm} بتوقيت بغداد."
    late = asset in ("gold", "oil") and d.weekday() != 4
    _, stop = _bgd(d, 14 if late else 13, 30 if late else 0)
    return ("البورصة مغلقة. " if asset in ("es", "nq") else "") + f"العقود الآجلة تتوقف {stop} وتعود {day} {hm} بتوقيت بغداد، و" + LOW


def entry(asset, iso):
    """عطلة يوم واحد لأصل، أو None."""
    cs = [c for c in ASSET[asset] if iso in BANK[c]]
    fx = asset.startswith("eur")
    mk = iso in MARKET_ONLY and not fx
    if not cs and not mk:
        return None
    d = date.fromisoformat(iso)
    if mk:
        what, name = "إغلاق السوق الأمريكية", MARKET_ONLY[iso]
    else:
        what = "عطلة البنوك " + " و".join(ADJ[c] for c in cs)
        name = "، ".join(dict.fromkeys(BANK[c][iso] for c in cs))
    if not fx and (mk or "US" in cs):
        text = _us_text(asset, iso, d)
    elif asset == "gold":
        text = "سوق لندن مغلقة، و" + LOW
    elif iso.endswith("-01-01"):
        text = "معظم بنوك العالم مغلقة، والتداول شبه متوقف."
    else:
        text = "سوق العملات تعمل، لكن السيولة أقل وقد يتسع فرق السعر."
    return {"date": iso, "day": DAYS[d.weekday()], "what": what, "name": name, "text": text}


def upcoming(asset, now, days=14):
    d0 = now.astimezone(BAGHDAD).date()
    out = [entry(asset, (d0 + timedelta(days=i)).isoformat()) for i in range(days + 1)]
    return [x for x in out if x]
