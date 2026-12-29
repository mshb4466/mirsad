"""ترجمة عناوين الأخبار الجيوسياسية إلى العربية (اختيارية وناعمة الفشل: بدونها يبقى العنوان الأصلي).
تعمل أثناء الجمع فقط (GitHub Actions). لا مفاتيح ولا أسرار. أول فشل يوقف بقية المحاولات لعدم تعطيل الجمع."""
import json
import os
import urllib.parse
import urllib.request

URL = "https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=ar&dt=t&q="
_CACHE = {}


def _is_arabic(s):
    return sum(1 for c in s if "؀" <= c <= "ۿ") > len(s) * 0.4


def translate_ar(text, timeout=6, opener=None):
    """يعيد النص بالعربية أو None عند الفشل. النص العربي أصلاً يُعاد كما هو."""
    t = (text or "").strip()
    if not t:
        return None
    if _is_arabic(t):
        return t
    if t in _CACHE:
        return _CACHE[t]
    if os.environ.get("MIRSAD_NO_NET"):
        return None
    try:
        op = opener or urllib.request.urlopen
        req = urllib.request.Request(URL + urllib.parse.quote(t), headers={"User-Agent": "Mozilla/5.0"})
        with op(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
        out = "".join(seg[0] for seg in data[0] if seg and seg[0]).strip()
        out = out or None
    except Exception:  # noqa: BLE001
        return None
    _CACHE[t] = out
    return out


def add_ar(items, translate=translate_ar):
    """يضيف title_ar لكل عنصر (حقل title). عند أول فشل يتوقف عن المحاولة (بقية العناصر بلا ترجمة)."""
    if translate is translate_ar and items:                  # طلب واحد لكل العناوين
        got = translate_many([it.get("title", "") for it in items])
        for it in items:
            t = " ".join((it.get("title") or "").split())
            it["title_ar"] = t if _is_arabic(t) else got.get(t)
        return items
    ok = True
    for it in items or []:
        if not ok:
            it["title_ar"] = None
            continue
        ar = translate(it.get("title", ""))
        it["title_ar"] = ar
        ok = ar is not None
    return items


# ───────── ترجمة دفعة واحدة ─────────
# الخدمة ترفض (429) الطلبات الكثيرة من عناوين GitHub المشتركة، لذلك: طلب واحد يحمل عدة عناوين، وأكثر من بوابة.
_LINES = ("https://translate.googleapis.com/translate_a/single?client=gtx&sl=en&tl=ar&dt=t",
          "https://translate.google.com/translate_a/single?client=gtx&sl=en&tl=ar&dt=t")
_LIST = "https://clients5.google.com/translate_a/t?client=dict-chrome-ex&sl=en&tl=ar"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/140 Safari/537.36"


def _post(url, body, timeout, opener):
    req = urllib.request.Request(url, data=body.encode("utf-8"), headers={"User-Agent": UA, "Content-Type": "application/x-www-form-urlencoded;charset=utf-8"})
    with (opener or urllib.request.urlopen)(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _via_list(ts, timeout, opener):
    d = _post(_LIST, "&".join("q=" + urllib.parse.quote(t) for t in ts), timeout, opener)
    return [x[0] if isinstance(x, list) else x for x in d]


def _via_lines(url):
    def f(ts, timeout, opener):
        d = _post(url, "q=" + urllib.parse.quote("\n".join(ts)), timeout, opener)
        return "".join(s[0] for s in d[0] if s and s[0]).split("\n")
    return f


def translate_many(titles, size=20, timeout=12, opener=None, wait=2, log=None):
    """{العنوان: ترجمته} لما نجح. بوابة ترفض تُترك ويُنتقل إلى التالية؛ دفعة لا يطابق عددها عدد العناوين تُرفض (حتى لا تختلط الترجمات)."""
    import time
    ts = list(dict.fromkeys(" ".join(t.split()) for t in titles if t and t.strip()))
    ways, out, why = [("list", _via_list)] + [(f"lines{i}", _via_lines(u)) for i, u in enumerate(_LINES)], {}, []
    if os.environ.get("MIRSAD_NO_NET") and not opener:
        return out
    for i in range(0, len(ts), size):
        part = ts[i:i + size]
        while ways:
            name, fn = ways[0]
            try:
                got = [str(x).strip() for x in fn(part, timeout, opener)]
                if len(got) != len(part):
                    raise ValueError(f"عدد {len(got)} بدل {len(part)}")
                out.update({t: g for t, g in zip(part, got) if g and any("؀" <= c <= "ۿ" for c in g)})
                break
            except Exception as e:  # noqa: BLE001
                why.append(f"{name}: {str(e)[:60]}")
                ways.pop(0)
                time.sleep(wait)
        if not ways:
            break
    if log is not None:
        log.extend(why)
    return out
