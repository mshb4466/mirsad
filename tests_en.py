# -*- coding: utf-8 -*-
"""الإنجليزية: كل نص عربي في الشيفرة يصل إلى الصفحة له ترجمة يدوية؛ والترجمة الآلية احتياط بذاكرة وفشل ناعم."""
import ast
import json
import os
import re
import tempfile

import en_texts as T

d = json.load(open("en_dict.json", encoding="utf-8"))
eng, AR = T.engine(d), re.compile("[\u0621-\u064a]")
MODS = ("assets earnings cot bias macro events_ctx verdict impact release_impact dashboard safety geo indicators auction collector quality health "
        "actuals gaps gamma runner holidays").split()
bad, n = [], 0
for f in MODS:
    t = ast.parse(open(f + ".py", encoding="utf-8").read())
    skip = set()
    for x in ast.walk(t):
        if isinstance(x, (ast.Module, ast.FunctionDef, ast.ClassDef)) and isinstance(x.body[0], ast.Expr) and isinstance(x.body[0].value, ast.Constant):
            skip.add(id(x.body[0].value))
        if isinstance(x, ast.Call) and (getattr(x.func, "id", "") == "print" or getattr(x.func, "attr", "") == "add_argument"):
            skip |= {id(y) for y in ast.walk(x)}
    for x in ast.walk(t):
        if isinstance(x, ast.Constant) and isinstance(x.value, str) and AR.search(x.value) and id(x) not in skip:
            n += 1
            if AR.search(eng(x.value)):
                bad.append((f, x.value))
s = open("index.html", encoding="utf-8").read()
js = re.sub(r"/\*.*?\*/", "", s[s.rindex("<script>"):], flags=re.S)
a = js.index("const EN = {")
js = js[:a] + js[js.index("\n};", a):]
for q in set(re.findall(r"'((?:[^'\\\n]|\\.)*)'", js)):
    q = re.sub(r"<[^>]+>", " ", q.replace("\\u2066", "").replace("\\u2069", ""))
    if AR.search(q) and q != "عربي" and "<" not in q and "u06" not in q and len(q.strip()) > 1:
        n += 1
        if AR.search(eng(q)):
            bad.append(("index.html", q))
assert not bad, f"نصوص بلا ترجمة إنجليزية ({len(bad)}): {bad[:8]}"
assert eng("البيئة تميل صعوداً على الذهب بقيادة: الدولار والتوترات الجيوسياسية") == "The environment tilts upward for Gold, led by: Dollar and Geopolitical tension", eng("البيئة تميل صعوداً على الذهب بقيادة: الدولار والتوترات الجيوسياسية")

tmp, cwd = tempfile.mkdtemp(), os.getcwd()
os.makedirs(tmp + "/docs")
json.dump(d, open(tmp + "/en_dict.json", "w", encoding="utf-8"))
json.dump({"a": "قفز المؤشر 12 مرة", "title_ar": "عنوان مترجم"}, open(tmp + "/docs/data.json", "w", encoding="utf-8"))
os.chdir(tmp)
calls = []
T.run(mt=lambda x: calls.append(x) or "The index jumped 12 times")
T.run(mt=lambda x: calls.append(x) or "")
out = json.load(open("docs/en.json", encoding="utf-8"))
assert len(calls) == 1 and out["texts"] == {"قفز المؤشر # مرة": "The index jumped # times"}
json.dump({"a": "نص آخر غريب"}, open("docs/data.json", "w", encoding="utf-8"))


def boom(_):
    raise OSError


T.run(mt=boom)
assert json.load(open("docs/en.json", encoding="utf-8"))["phrases"]

# العناوين الإنجليزية ← عربية: مرة واحدة لكل عنوان، والفشل يبقي الأصل، والذاكرة لا تصل إلى صفحة الإنجليزية
nd = {"week_news": {"topics": [{"items": [{"title": "Stocks fall"}, {"title": "خبر عربي"}]}]}, "alerts": [{"headlines": ["Stocks fall", "Oil up"]}]}
json.dump(nd, open("docs/data.json", "w", encoding="utf-8"), ensure_ascii=False)
seen = []
for _ in (1, 2):
    json.dump(nd, open("docs/data.json", "w", encoding="utf-8"), ensure_ascii=False)
    T.run(mt=boom, tr=lambda s: seen.append(s) or (None if s == "Oil up" else "الأسهم تهبط"))
o = json.load(open("docs/data.json", encoding="utf-8"))
assert seen == ["Stocks fall", "Oil up", "Oil up"], seen
assert [i["title_ar"] for i in o["week_news"]["topics"][0]["items"]] == ["الأسهم تهبط", None] and o["alerts"][0]["headlines_ar"] == ["الأسهم تهبط", None]
assert "__ar" not in json.load(open("docs/en.json", encoding="utf-8"))["texts"] and json.load(open("en_cache.json", encoding="utf-8"))["__ar"]
os.chdir(cwd)
print(f"نجحت كل الاختبارات: {n} نصاً مترجماً")
