"""فلتر صلة الأخبار بالأصل: كل خبر يجب أن يذكر عنوانه موضوع المحور نفسه، ولا يكون رياضة أو وفيات أو صفحة أسعار أو إعلان شراء.
بحث Google يطابق كلمات متفرقة (Powell مدرب، Kiwi كريكت، Brent جسر، «Wall Street» كل ما تنشره WSJ)، لذلك لا يُعتمد عليه وحده."""
import re

I = re.I
BAD_SRC = re.compile(r"sport|espn|\bnfl\b|\bnba\b|athletic|hoops|people\.com|legacy|obituar|funeral|robinhood|bybit|facebook|howl\.link|dvids|eurekalert", I)
BAD = re.compile(
    r"\b(football|basketball|baseball|soccer|cricket|rugby|hockey|golf|nfl|nba|mlb|nhl|quarterback|touchdown|coach(es|ing)?|playoffs?|super bowl|world cup|premier league|"
    r"obituary|funeral|girlfriend|boyfriend|wedding|celebrity|recipe|tamales?|cosmic|telescope|banknotes?|into hiding|steakhouse|restaurant|playstation|archbishop|bible|polymarket|river stories|lake powell|glen powell)\b"
    r"|^(essay|opinion|letters?( of \d+)?|review|sponsored)\s*[|:]|\| opinion"
    r"|^convert \d|^form (d|4|8-k|s-1)\b|prediction market|price (range )?(at|on) (dec|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|\d{1,2} ?(am|pm))|price on \w+ \d{1,2}, 20\d\d|exchange rate \w+ \d{1,2} 20\d\d|on selected date|live chart|settlements?$|\bFX(_IDC)?:"
    r"|should you (buy|sell)|time to (buy|sell)\?|\ba (buy|sell) (right )?now|stocks? (to (buy|watch)|for tariffs|benefiting)|^prediction:|\$[\d,]+ investment|investment opportunity|greg abel know|wife.s inheritance|piling into"
    r"|(here.s (the price|how you should|where i)|i.d (start|love)|i would buy|how much \w+ stock you need|buying opportunity|still buying|sell ratings|coiled spring|buy or sell|buffett buy|^roundup:|next 10 years|worth this much)|^(us stocks? to watch|\d+ (us )?stocks)|_TITLE_|press releases?$", I)

_FED = r"\bFed\b|\bFed[’']s\b|Federal Reserve|\bFOMC\b|Jerome Powell|\bPowell\b.*\b(rates?|inflation|policy|patience|economy|cuts?)\b|\bWarsh\b"      # حساس لحالة الأحرف: fed = «أُطعم»
_ECB = r"\bECB\b|Lagarde|Schnabel|\bEuro ?zone\b|\beuro ?zone\b|\bEUR/?USD\b|\b[Ee]uro\b"
_US = re.compile(r"\bU\.?S\.?\b|\bTrump|White House|\bAmerica|\bFed\b|Federal Reserve|\bPCE\b")
_FOREIGN = re.compile(r"\b(Africa|Spain|Brazil|China|Chinese|Iran|Canad|Japan|Tokyo|India|Pakistan|Turk|Egypt|Nigeria|Ghana|Kenya|Argentin|Mexic|Russia|Ukrain|Britain|U\.?K\.?\b|German|French|France|Euro|Austral|New Zealand|Korea|Philippine|Vietnam|Sri Lanka|Bangladesh)", I)
_LOCAL = re.compile(r"\b(chicago|city council|mayor|county|school|utility|electricity tariffs?|power companies|lamb|sheep|farm|furniture|bakin|state budget)\b", I)
_FXOTHER = re.compile(r"\b(cuba[’']?s? (informal|currency)|informal (currency )?market|in cuba|pakistan|riyal|dirham|rubel|rouble|ruble|bcse|hryvnia|egp|egyptian|naira|rupee|inr|peso|taka|cedi|shilling)\b|\bN\d,\d{3}", I)
_CO = r"\b(Apple|Microsoft|Nvidia|NVIDIA|Amazon|Alphabet|Google|Meta|Tesla)\b"
_COT = re.compile(r"earning|guidance|revenue|profit|probe|antitrust|lawsuit|sue[sd]?\b|charge|subpoena|chip|export|\bban|shares|stock|deliver|capex|spending|sales|tariff|downgrad|upgrad|outlook", I)


def _r(p, f=0):
    return re.compile(p, f)


# (الأصل، المحور) → (يجب أن يطابق، يجب ألا يطابق)
_FEDR = (_r(_FED + r"|[Mm]anufacturing activity"), _r(r"\$1 coin|debit card|en banc|check processing", I))
_ECBR = (_r(_ECB), _r(r"no cash|digital euro|coins? (and|while)|\d+ years of the euro|S\$", I))
RULES = {
    "fed": _FEDR,
    "es/stocks": (_r(r"S&P ?500|wall st(reet)?\b|\bstocks?\b|nasdaq|\bdow\b|e-mini|equit(y|ies)|premarket|market(s|['’]s)? (swings|week)", I), _r(r"asian (stocks|markets)|insulting|iconic", I)),
    "es/companies": (_r(_CO), _r(r"apple international|lawyer|gas-station|casey|no date found", I)),
    "es/macro": (_r(r"inflation|\bcpi\b|\bpce\b|\bppi\b|jobs report|payroll|unemployment|jobless|\bgdp\b|consumer (sentiment|spending|confidence)|retail sales|personal incomes?|hiring", I), _r(r"fewer gifts|credit scores|\bchristmas\b", I)),
    "es/policy": (_r(r"tariff|treasury yield|debt ceiling|government shutdown|trade (truce|war|deal)", I), _LOCAL),
    "es/geo": (_r(r"\b(oil|crude|tankers?|hormuz|opec|strikes?|struck|attacks?|missiles?|sanctions?|ceasefire|truce|blockade|war|military|drones?)\b|chip.export|export (bill|curbs|controls)", I), _r(r"poisoning the gulf|taliban|less willing|criminal probe", I)),
    "nq/main": (_r(r"nasdaq|\btech\b|semiconductor|\bchip|nvidia|\bnvda\b|\bqqq\b|micron|\bamd\b|broadcom|big tech|magnificent seven|\bAI\b", I), None),
    "gold/main": (_r(r"\bgold\b|bullion|precious metals?|\bxau", I), _r(r"\bgold (medal|star|coast|rush|cup|glove)|\binc\.?$|jewel+ery|\bkarat|gold (rate|loan)s? |per gram|2[24]k\b|\bRs\.? ?\d|₹|\brp ?\d|\bJD ?\d|\bSYP\b|\bEGP\b|lakh|how to sell|local market|bangladesh|in (syria|egypt|baghdad)", I)),
    "gold/cb": (_r(r"\bgold\b|bullion", I), _r(r"\bgold (medal|star|coast|cup)|₹|\bRs\.? ?\d|lakh|latest gold price", I)),
    "oil/main": (_r(r"\boil\b|\bcrude\b|\bWTI\b|petroleum|brent (crude|futures|falls|rises|slips|edges|holds|climbs|hits|tops|drops|settles|steady|nears)", I), _r(r"phenol|somewhat crude|heating oil|new hampshire|(olive|palm|cooking|seed|soybean) oil|crude (joke|remark|comment|weapon)|visual capitalis", I)),
    "oil/opec": (_r(r"\bopec\b|hormuz|crude|\boil\b|tankers?|inventor(y|ies)|naval blockade", I), _r(r"cafe|poisoning|democrats|visual capitalis", I)),
    "btc/main": (_r(r"bitcoin|\bbtc\b", I), _r(r"checkout|satoshis worth|made \$\d+|gained \$\d+|taxable", I)),
    "btc/etf": (_r(r"(?=.*(bitcoin|\bbtc\b|crypto))(?=.*(\betfs?\b|\bibit\b|inflow|outflow))", I), _r(r"taxable", I)),
    "eurusd/main": (_r(r"\beuro\b|\bEUR|dollar index|\bdxy\b|\b(us |u\.s\. )?dollar (climbs|rises|falls|gains|slips|strengthens|weakens|firms|holds|steadies|eases|jumps|drops|heads|edges)", I), _FXOTHER),
    "central": _ECBR,
    "eurjpy/main": (_r(r"\byen\b|\bboj\b|bank of japan|(usd|eur)/?jpy|tokyo inflation|japan(ese|['’]s)? (inflation|bonds|yields)|dollar-yen|us-japan rate", I), _r(r"hotel|digital money|toyota|reserve holdings", I)),
    "eurgbp/main": (_r(r"\bsterling\b|\bGBP|\bEUR/?GBP|bank of england|\bboe\b|\b(british|the) pound\b|\bpound (to (us )?(dollar|euro)\b|falls|rises|slips|gains|holds|steadies|hits|drops|climbs|edges)|\buk (inflation|gdp|gilt|rates?)", I),
                    _r(_FXOTHER.pattern + r"|\d+[- ]pounds?\b|vehicle tax|derivatives|to (australian|new zealand|canadian)", I)),
    "eurnzd/main": (_r(r"\brbnz\b|new zealand dollar|\bnzd\b|\b(aud|eur|gbp)/?nzd|nzd/?usd|kiwi dollar|new zealand['’]?s? (economy|inflation|gdp|cpi|rates?|central bank|dairy|exports|jobless|unemployment)|fonterra|dairy (prices|auction)", I),
                    _r(r"\b(usdc|usdt|btc|eth|sol|twt|pyusd)\b.*\bnzd\b|\bnzd\)?\b.*\b(usdc|usdt|btc|eth|sol)\b", I)),
}


def rule(asset, topic):
    return RULES.get(f"{asset}/{topic}") or RULES.get(topic)


def general_ok(title, src=""):
    """يستبعد الرياضة والوفيات وصفحات الأسعار ومقالات «هل تشتري؟» من أي قائمة."""
    return bool(title) and not BAD_SRC.search(src or "") and not BAD.search(title)


def ok(asset, topic, title, src=""):
    if not general_ok(title, src):
        return False
    r = rule(asset, topic)
    if r and (not r[0].search(title) or (r[1] and r[1].search(title))):
        return False
    if asset == "es" and topic in ("macro", "policy") and _FOREIGN.search(title) and not _US.search(title):
        return False
    if asset == "es" and topic == "companies" and not _COT.search(title):
        return False
    return True


_STOP = set("the a an of to in on for as and or at by with from its is are be after over amid says say said s us u new more than that this it his her will could about into up down news reuters".split())


def words(title):
    return {w for w in re.findall(r"[a-z0-9&%.]+", title.lower().replace("’", "'").replace("federal reserve", "fed").replace("u.s.", "us")) if w.strip(".") not in _STOP and len(w) > 1}


def similar(a, b):
    """خبران بصياغة مختلفة لنفس الحدث: نصف الكلمات المهمة مشتركة على الأقل."""
    a, b = words(a), words(b)
    return bool(a and b) and len(a & b) >= 3 and len(a & b) / min(len(a), len(b)) >= 0.6


def clean(data, asset):
    """ينظّف نتيجة محفوظة {محور: {label, items}} بالقواعد نفسها (حتى تختفي الأخبار القديمة غير المناسبة فوراً)."""
    out = {}
    for t, o in (data or {}).items():
        items = [i for i in o.get("items", []) if ok(asset, t, i.get("title", ""), i.get("src", ""))]
        if items:
            out[t] = {**o, "items": items}
    return out
