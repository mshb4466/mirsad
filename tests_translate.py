"""الترجمة بدفعات: تحويل بين البوابات، ورفض الدفعة المختلطة."""
import io
import json
import urllib.error
import urllib.parse

import translate as t


class R(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): return False


calls = []


def op(block=(), short=()):
    def f(req, timeout=0):
        host = urllib.parse.urlparse(req.full_url).netloc.split(".")[0]
        calls.append(host)
        if host in block:
            raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {}, None)
        q = urllib.parse.parse_qs(req.data.decode())["q"]
        if host == "clients5":
            r = ["خبر " + x for x in q]
            return R(json.dumps(r[:-1] if host in short else r).encode())
        return R(json.dumps([[["خبر " + x + "\n", x] for x in q[0].split("\n")[:-1]] + [["خبر " + q[0].split("\n")[-1], ""]]]).encode())
    return f


T = [f"Title {i} & more" for i in range(45)]
W = {x: "خبر " + x for x in T}
assert t.translate_many(T, opener=op(), wait=0) == W and calls == ["clients5"] * 3, calls
calls.clear(); L = []
assert t.translate_many(T, opener=op(block=("clients5",)), wait=0, log=L) == W and calls == ["clients5"] + ["translate"] * 3 and "429" in L[0]
assert t.translate_many(T, opener=op(short=("clients5",)), wait=0) == W                       # عدد مختلف: لا يُؤخذ
assert t.translate_many(T, opener=op(block=("clients5", "translate")), wait=0) == {}
print("نجحت ترجمة الدفعات")
