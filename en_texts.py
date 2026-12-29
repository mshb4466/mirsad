# -*- coding: utf-8 -*-
"""
مِرصاد — ملف اللغة الإنجليزية للواجهة: يكتب docs/en.json من القاموس اليدوي en_dict.json.
أي نص عربي في البيانات لا يغطيه القاموس يُترجم آلياً (الخدمة نفسها في translate.py) ويُحفظ في en_cache.json، فلا يُطلب مرتين.
فشل الترجمة ناعم: يبقى النص عربياً حتى التشغيل التالي. لا يمس العربية ولا أي حساب.
"""
import json
import os
import re
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from translate import translate_ar, translate_many

AR = re.compile("[\u0621-\u064a]")
NUM = re.compile(r"\d[\d.,:]*")
B = "\u0610-\u061a\u0620-\u065f"
MAX_NEW, MAX_SEC, KEEP = 60, 40, 1500
MAX_AR, AR_KEY = 140, "__ar"                             # ذاكرة العناوين العربية داخل en_cache.json نفسه
URL = "https://translate.googleapis.com/translate_a/single?client=gtx&sl=ar&tl=en&dt=t&q="


def norm(s):
    return " ".join(re.sub("[\u2066\u2069\u200e\u200f]", "", s).split())


def engine(d):
    ks = sorted((k for k in d["phrases"] if AR.search(k)), key=len, reverse=True)
    alt = "|".join(map(re.escape, ks))
    rx = re.compile(f"(?<![{B}])(?:({alt})|و({alt}))(?![{B}])")
    rules = [(re.compile(a), re.sub(r"\$(\d)", r"\\\1", b)) for a, b in d["rules"]]

    def run(s):
        k = norm(s)
        if k in d["phrases"]:
            return d["phrases"][k]
        for a, b in rules:
            k = a.sub(b, k)
        return rx.sub(lambda m: d["phrases"][m.group(1)] if m.group(1) else "and " + d["phrases"][m.group(2)], k)
    return run


def strings(o, key=""):
    if isinstance(o, dict):
        for k, v in o.items():
            if k not in ("title_ar", "headlines_ar"):
                yield from strings(v, k)
    elif isinstance(o, list):
        for v in o:
            yield from strings(v, key)
    elif isinstance(o, str) and AR.search(o):
        yield o


def translate(s):
    req = urllib.request.Request(URL + urllib.parse.quote(s), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=8) as r:
        data = json.loads(r.read().decode("utf-8"))
    return "".join(x[0] for x in data[0] if x and x[0]).strip()


def ar_titles(docs, cache, tr=None):
    """العكس: عناوين الأخبار الإنجليزية ← عربية (title_ar وheadlines_ar) في الملفين المنشورين. ما يفشل يبقى بلغته الأصلية حتى التشغيل التالي."""
    objs, want = {f: load(os.path.join(docs, f), None) for f in ("data.json", "assets.json")}, []

    def scan(o, news):
        """عناوين أخبار الأسبوع (الشريط السفلي) أولاً، ثم عناوين التنبيهات."""
        if isinstance(o, dict):
            if news and isinstance(o.get("topics"), list):
                want.extend(it.get("title") for g in o["topics"] for it in g.get("items") or [])
            if not news and isinstance(o.get("headlines"), list):
                want.extend(o["headlines"])
            for v in o.values():
                scan(v, news)
        elif isinstance(o, list):
            for v in o:
                scan(v, news)
    for news in (True, False):
        for o in objs.values():
            scan(o, news)
    want = list(dict.fromkeys(s for s in want if isinstance(s, str) and s.strip() and not AR.search(s)))
    todo, t0, fails = [s for s in want if s not in cache][:MAX_AR], time.time(), []

    def one(s):
        if len(fails) >= 6 or time.time() - t0 > MAX_SEC:      # الخدمة متوقفة أو انتهى الوقت: الباقي في التشغيل التالي
            return None
        out = tr(s)
        if not out:
            fails.append(s)
        return out
    why = []
    if tr is None:                                           # الوضع الفعلي: دفعات قليلة بدل طلب لكل عنوان (كان يُرفض 429)
        res = translate_many(todo, log=why) if todo else {}
        got = {s: res[k] for s in todo for k in [" ".join(s.split())] if k in res}
    else:
        with ThreadPoolExecutor(5) as ex:
            got = {s: o for s, o in zip(todo, ex.map(one, todo)) if o}
    used = {s: v for s in want for v in [got.get(s) or cache.get(s)] if v and AR.search(v)}
    get = used.get

    def walk(o):
        if isinstance(o, dict):
            if isinstance(o.get("topics"), list):
                for g in o["topics"]:
                    for it in g.get("items") or []:
                        it["title_ar"] = it.get("title_ar") or get(it.get("title"))
            if isinstance(o.get("headlines"), list):
                o["headlines_ar"] = [get(h) for h in o["headlines"]]
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    for f, o in objs.items():
        p = os.path.join(docs, f)
        if o:
            walk(o)
            with open(p + ".tmp", "w", encoding="utf-8") as fh:
                json.dump(o, fh, ensure_ascii=False)
            os.replace(p + ".tmp", p)
    print(f"العناوين بالعربية: {len(used)} (جديد: {len(got)}، بلا ترجمة بعد: {len(want) - len(used)})" + (" · رُفض: " + " | ".join(why) if why else ""))
    rest = [(s, v) for s, v in cache.items() if s not in used and isinstance(v, str)][-400:]      # عنوان يغيب ثم يعود لا يُترجم مرتين
    return {**dict(rest), **used}


def template(src, out):
    """(مفتاح، قيمة) بالأرقام مقنّعة إن بقيت بترتيبها، وإلا النص كما هو."""
    if NUM.findall(src) == NUM.findall(out):
        return NUM.sub("#", src), NUM.sub("#", out)
    return src, out


def load(p, d):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return d


def run(docs="docs", mt=translate, tr=None):
    d, cache = load("en_dict.json", None), load("en_cache.json", {})
    if not d:
        raise SystemExit("en_dict.json مفقود")
    ar = cache.pop(AR_KEY, {})
    try:
        ar = ar_titles(docs, ar, tr)
    except Exception as e:  # noqa: BLE001
        print("تعذّرت ترجمة العناوين:", str(e)[:120])
    eng, t0, new, seen = engine(d), time.time(), 0, set()
    for f in ("data.json", "assets.json"):
        for s in strings(load(os.path.join(docs, f), {})):
            k = norm(s)
            if k in seen or k in cache or NUM.sub("#", k) in cache or not AR.search(eng(k)):
                continue
            seen.add(k)
            if new >= MAX_NEW or time.time() - t0 > MAX_SEC:
                break
            try:
                out = mt(k)
            except Exception:  # noqa: BLE001
                t0 = 0                                   # الخدمة متوقفة: لا محاولات أخرى في هذا التشغيل
                break
            if out and not AR.search(out):
                a, b = template(k, out)
                cache[a] = b
                new += 1
    cache = dict(list(cache.items())[-KEEP:])
    for p, o in (("en_cache.json", {**cache, AR_KEY: ar}), (os.path.join(docs, "en.json"), {**d, "texts": cache})):
        with open(p, "w", encoding="utf-8") as f:
            json.dump(o, f, ensure_ascii=False, separators=(",", ":") if p != "en_cache.json" else None, indent=0 if p == "en_cache.json" else None)
    print(f"الإنجليزية: {len(d['phrases'])} عبارة يدوية، {len(cache)} نص آلي (جديد: {new}، بلا ترجمة بعد: {len(seen) - new})")


if __name__ == "__main__":
    run()
